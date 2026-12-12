"""Adapt experiment-owned CSV summaries to figures and native ICML tables.

This is a presentation layer: it selects defined rows, carries support and units,
formats values, and records provenance. It does not fit, bootstrap, or average
risk. Blank CSV cells are undefined; a missing required result row is an error.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path


OPEN = {
    "arc_challenge": "ARC-Challenge",
    "bbh": "BBH",
    "gpqa": "GPQA",
    "ifeval": "IFEval",
    "mmlu_pro": "MMLU-Pro",
    "musr": "MuSR",
    "openllm_math": "Open LLM Math",
}
HELM = {
    "commonsense": "CommonSense",
    "gsm": "GSM",
    "legalbench": "LegalBench",
    "math": "MATH",
    "med_qa": "MedQA",
    "mmlu": "MMLU",
}
REGIMES = {
    "publisher": ("Open LLM / publisher holdout", OPEN),
    "name_random": ("Open LLM / model-name holdout", OPEN),
    "row_random": ("HELM / row-random", HELM),
}
METHODS = {
    "srs": "Simple random sample",
    "stratified": "Difficulty stratification",
    "correct_anchor": "Correctness anchors",
    "irt_anchor": "IRT anchors",
    "pirt_anchor": "p-IRT on anchors",
    "gpirt_anchor": "gp-IRT on anchors",
    "pirt_srs": "p-IRT on random items",
    "gpirt_srs": "gp-IRT on random items",
    "ridge_anchor": "Ridge on anchors",
    "ridge_forward": "Ridge on forward selection",
    "audit_joint": "Paired residual audit",
}
BUDGETS = (16, 32, 64)
PRIMARY_BUDGET = 32
MEASURES = ("rmse_pp", "mae_pp", "near_error_pp", "spearman", "kendall")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"Invalid header in {path}")
        rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Empty or malformed records in {path}")
    return rows


def index(rows: list[dict], *keys: str) -> dict[tuple, dict]:
    out = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in out:
            raise ValueError(f"Duplicate result key {key} for {keys}")
        out[key] = row
    return out


def numeric(row: dict, key: str, *, required: bool = False) -> float | None:
    raw = row[key]
    if raw is None or str(raw).strip().casefold() in {"", "nan", "none", "null", "na", "n/a"}:
        if required:
            raise ValueError(f"Missing required value {key} in {row}")
        return None
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite {key} in {row}")
    return value


def count(row: dict, key: str) -> int:
    value = numeric(row, key, required=True)
    if value < 0 or int(value) != value:
        raise ValueError(f"Non-count {key} in {row}")
    return int(value)


def primary_view(rows: list[dict]) -> dict:
    by_endpoint = {}
    for row in rows:
        endpoint = row["endpoint"]
        try:
            key = {"rmse": "score_rmse", "near_order_error": "near_order_error"}[endpoint]
        except KeyError:
            raise ValueError(f"Unexpected primary endpoint {endpoint!r}") from None
        if not row.get("excluded_publisher"):
            by_endpoint.setdefault(key, []).append(row)
    if set(by_endpoint) != {"score_rmse", "near_order_error"}:
        raise ValueError(f"Expected both co-primary endpoints, got {set(by_endpoint)}")
    output = {"benchmarks": list(OPEN.values())}
    for key, selected in by_endpoint.items():
        keyed = index(selected, "benchmark")
        if set(keyed) != {(bm,) for bm in (*OPEN, "MACRO")}:
            raise ValueError(f"{key}: expected seven Open LLM matrices and MACRO")
        macro = keyed[("MACRO",)]
        margin = numeric(macro, "margin_pp", required=True)
        values = {}
        for bm, label in OPEN.items():
            row = keyed[(bm,)]
            n = count(row, "n_rows" if key == "score_rmse" else "n_pairs")
            value = numeric(row, "estimate_pp", required=n > 0)
            if n == 0 and value is not None:
                raise ValueError(f"{key}, {bm}: estimate supplied with empty support")
            values[label] = value
        x = numeric(macro, "estimate_pp", required=any(v is not None for v in values.values()))
        summary = None
        if x is not None:
            group = [numeric(macro, k, required=True) for k in ("lo_pp", "hi_pp")]
            expanded = [numeric(macro, k) for k in ("expanded_lo_pp", "expanded_hi_pp")]
            if expanded.count(None) == 1:
                raise ValueError(f"{key}: partial MC-expanded interval")
            summary = {
                "estimate_pp": x,
                "group_interval_pp": group,
                "mc_expanded_interval_pp": expanded if None not in expanded else None,
            }
        output[key] = {"benchmarks": values, "margin_pp": margin, "macro": summary}
    return output


def risk_view(rows: list[dict]) -> dict:
    selected = [row for row in rows if row["regime"] == "publisher"
                and count(row, "budget") == PRIMARY_BUDGET
                and row["benchmark"] in OPEN and row["method"] in {"audit_lambda1", "audit_joint"}]
    keyed = index(selected, "benchmark", "endpoint", "method")
    out = {"benchmarks": list(OPEN.values())}
    for endpoint in ("score", "near_gap"):
        values = {}
        for bm, label in OPEN.items():
            unit, tuned = (keyed[(bm, endpoint, method)] for method in ("audit_lambda1", "audit_joint"))
            n = count(unit, "n_cases")
            if n != count(tuned, "n_cases"):
                raise ValueError(f"{bm}/{endpoint}: unequal matched comparison support")
            if n == 0:
                values[label] = None
                continue
            x = numeric(unit, "core_bias2_pp2", required=True)
            if not math.isclose(x, numeric(tuned, "core_bias2_pp2", required=True), rel_tol=1e-10, abs_tol=1e-12):
                raise ValueError(f"{bm}/{endpoint}: different core errors across the same-core variants")
            values[label] = {
                "core_squared_error_pp2": x,
                "unit_power_variance_pp2": numeric(unit, "exact_audit_var_pp2", required=True),
                "tuned_power_variance_pp2": numeric(tuned, "exact_audit_var_pp2", required=True),
            }
        out[endpoint] = {"benchmarks": values}
    return out


TEX_ESCAPE = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


def tex(text: str) -> str:
    return "".join(TEX_ESCAPE.get(ch, ch) for ch in text)


def fmt(value: float | None, digits: int = 2, *, signed: bool = False) -> str:
    if value is None:
        return r"\textemdash{}"
    number = format(value, f".{digits}f")
    if float(number) == 0:
        # Do not turn a hidden negative zero into an apparent benefit.
        number = format(0.0, f".{digits}f")
    elif signed and value > 0:
        number = "+" + number
    return f"${number}$" if number.startswith(("+", "-")) else number


def cell(row: dict, name: str, digits: int = 2) -> str:
    return fmt(numeric(row, name), digits)


def integer(row: dict, name: str) -> str:
    return f"{count(row, name):,}"


def line(cells) -> str:
    return " & ".join(cells) + r" \\"


def tabular(columns: str, rows: list[str], *, padding: int = 3) -> str:
    return "\n".join([
        r"\begingroup\small", rf"\setlength{{\tabcolsep}}{{{padding}pt}}",
        rf"\begin{{tabular}}{{@{{}}{columns}@{{}}}}", r"\toprule",
        *rows, r"\bottomrule", r"\end{tabular}\endgroup", "",
    ])


def _get_metric(keyed, regime, bm, budget, method) -> dict:
    return keyed[(regime, bm, str(budget), method)]


def metric_index(rows: list[dict]) -> dict:
    return index(rows, "regime", "benchmark", "budget", "method")


def measure_values(row: dict) -> list[str]:
    return [cell(row, k, 3 if k in ("spearman", "kendall") else 2) for k in MEASURES]


def support(keyed, regime, bm, budget) -> dict:
    relevant = [_get_metric(keyed, regime, bm, budget, method) for method in METHODS]
    for field in ("n_rows", "n_pairs", "n_panels", "n_near_panels", "n_exact_truth_ties"):
        if len({count(row, field) for row in relevant}) > 1:
            raise ValueError(f"Unequal {field} across methods in {regime}/{bm}/{budget}")
    return relevant[0]


def main_comparison(keyed) -> str:
    rows = [
        line(["", r"\multicolumn{5}{c}{Publisher holdout}", r"\multicolumn{2}{c}{Model-name holdout}",
              r"\multicolumn{2}{c}{HELM row-random}"]),
        r"\cmidrule(lr){2-6}\cmidrule(lr){7-8}\cmidrule(l){9-10}",
        line(["Method", "RMSE", "MAE", "Near error", "Spearman", "Kendall", "RMSE", "Near error", "RMSE", "Near error"]),
        r"\midrule",
    ]
    for method, label in METHODS.items():
        publisher, named, helm = [_get_metric(keyed, regime, "MACRO", PRIMARY_BUDGET, method) for regime in REGIMES]
        name = r"\textbf{" + tex(label) + "}" if method == "audit_joint" else tex(label)
        rows.append(line([name, *measure_values(publisher), cell(named, "rmse_pp"), cell(named, "near_error_pp"),
                          cell(helm, "rmse_pp"), cell(helm, "near_error_pp")]))
    supports = []
    for regime in REGIMES:
        by_method = [_get_metric(keyed, regime, "MACRO", PRIMARY_BUDGET, k) for k in METHODS]
        fields = ("n_rows", "n_pairs", "n_benchmarks", "n_defined_near_benchmarks")
        all_counts = {tuple(count(r, f) for f in fields) for r in by_method}
        if len(all_counts) != 1:
            raise ValueError(f"Different macro support across methods in {regime!r}")
        supports.append(tuple(f"{x:,}" for x in all_counts.pop()))
    rows.append(r"\midrule")
    for label, i, j in (("Rows / near pairs", 0, 1), ("Matrices: score / near", 2, 3)):
        rows.append(line([label, *(rf"\multicolumn{{{n}}}{{c}}{{{s[i]} / {s[j]}}}"
                                  for n, s in zip((5, 2, 2), supports, strict=True))]))
    return "% Generated from reproduction/summary/metrics.csv.\n" + tabular("l" + "r" * 9, rows)


def _table(label: str, caption: str, contents: str) -> str:
    return "\n".join([r"\begin{table}[tbp]", r"\centering", rf"\caption{{{caption}}}",
                      rf"\label{{tab:sparse-detail-{label}}}", contents, r"\end{table}", ""])


def _support_tables(keyed) -> str:
    chunks = []
    for regime, (suite, labels) in REGIMES.items():
        rows = [line(["Matrix", "Rows", "Panels", "Near panels", "Near pairs", "Exact truth ties"]), r"\midrule"]
        for bm, name in labels.items():
            r = support(keyed, regime, bm, PRIMARY_BUDGET)
            # This support is a function of panel membership, not of acquisition budget.
            for budget in BUDGETS:
                other = support(keyed, regime, bm, budget)
                for field in ("n_rows", "n_pairs", "n_panels", "n_near_panels", "n_exact_truth_ties"):
                    if count(other, field) != count(r, field):
                        raise ValueError(f"Truth support differs by budget in {regime}/{bm}")
            rows.append(line([tex(name), *(integer(r, k) for k in
                            ("n_rows", "n_panels", "n_near_panels", "n_pairs", "n_exact_truth_ties"))]))
        chunks.append(_table(f"support-{regime}", f"Held-out support, {tex(suite)}. "
                             "Pairs are formed only within fitted panels. Near pairs exclude exact truth ties.",
                             tabular("lrrrrr", rows, padding=6)))
    return "\n".join(chunks)


def _metrics_table(keyed, regime: str, bm: str, suite: str, label: str) -> str:
    rows = [line(["Method", "RMSE", "MAE", "Near", "Panel near", "Spearman", "Kendall",
                  r"Tie (\%)", "Undef. S", "Undef. K", "Draws"])]
    for budget in BUDGETS:
        rows += [r"\midrule", line([rf"\multicolumn{{11}}{{l}}{{\textit{{{budget} target items}}}}"])]
        for method, name in METHODS.items():
            r = _get_metric(keyed, regime, bm, budget, method)
            rows.append(line([tex(name), *(cell(r, k) for k in (*MEASURES[:3], "near_panel_equal_error_pp")),
                              *(cell(r, k, 3) for k in MEASURES[3:]), cell(r, "pred_near_tie_pct"),
                              *(integer(r, k) for k in ("n_spearman_undefined", "n_kendall_undefined", "draws"))]))
    return _table(f"{regime}-{bm}", f"{tex(label)} ({tex(suite)}). "
                  "RMSE, MAE, and order errors in percentage points.", tabular("l" + "r" * 10, rows, padding=3))


def coverage_table(records: list[dict]) -> str:
    keyed = index(records, "benchmark")
    rows = [line(["Matrix", "Items", "Rows", "Names", "Repeated IDs", "Publishers", "All hard", "All easy"])]
    for suite, labels in (("Open LLM", OPEN), ("HELM", HELM)):
        rows += [r"\midrule", line([rf"\multicolumn{{8}}{{l}}{{\textit{{{suite}}}}}"])]
        for bm, name in labels.items():
            r = keyed[(bm,)]
            rows.append(line([tex(name), integer(r, "n_items"), integer(r, "n_rows"),
                              *(integer(r, k) if r[k] else r"\textemdash{}" for k in ("n_names", "n_repeat_ids", "n_publishers")),
                              integer(r, "all_hard_items"), integer(r, "all_easy_items")]))
    return _table("coverage", "Archived binary matrices. Counts refer to stored rows and columns. Repeated IDs count "
                  "distinct normalized names attached to more than one row. All hard/easy counts report columns "
                  "answered correctly by no/every archived row; all columns enter the reference score. "
                  "HELM has no verified row-to-name alignment.", tabular("lrrrrrrr", rows, padding=5))


def metrics_appendix(keyed, coverage: list[dict]) -> str:
    text = [r"\section{Detailed evaluation results}\label{sec:sparse-detail}",
            r"Near is pair-weighted near-tie order error; Panel near weights defined panels equally.",
            r"Kendall is $\tau_b$, the Kendall correlation with ties.",
            r"Tie (\%) is the share of eligible near pairs with predicted ties.",
            r"Undef. S and Undef. K count undefined Spearman and Kendall calculations at the panel-draw level; draws denote acquisition draws used in the summary.",
            r"An em dash denotes an undefined statistic, not zero. Held-out row counts count archived evaluation rows, not distinct lineages.",
            coverage_table(coverage), _support_tables(keyed)]
    for regime, (suite, labels) in REGIMES.items():
        text.append(_metrics_table(keyed, regime, "MACRO", suite, "Equal-weight matrix mean"))
        for bm, label in labels.items():
            text.append(_metrics_table(keyed, regime, bm, suite, label))
        # Flush detailed floats before the next split regime.
        text.append(r"\clearpage")
    return "\n".join(text) + "\n"


def interval(row: dict, lo: str, hi: str, digits: int = 2) -> str:
    a, b = numeric(row, lo), numeric(row, hi)
    if a is None and b is None:
        return r"\textemdash{}"
    if a is None or b is None or a > b:
        raise ValueError(f"Invalid interval in {row}")
    values = [fmt(x, digits).strip("$") for x in (a, b)]
    return f"$[{values[0]},\\,{values[1]}]$"


def primary_appendix(records: list[dict]) -> str:
    out = []
    for endpoint, label, count_key in (("rmse", "score RMSE", "n_rows"),
                                       ("near_order_error", "near-tie order error", "n_pairs")):
        keyed = index([r for r in records if r["endpoint"] == endpoint and not r.get("excluded_publisher")], "benchmark")
        rows = [line(["Matrix", "Support", "Contrast", "Group interval", "MC half-width", "Single-draw range"]), r"\midrule"]
        for bm, name in (*OPEN.items(), ("MACRO", "Equal-weight mean")):
            r = keyed[(bm,)]
            if bm == "MACRO":
                rows.append(r"\midrule")
            rows.append(line([tex(name), integer(r, count_key), fmt(numeric(r, "estimate_pp"), signed=True),
                              interval(r, "lo_pp", "hi_pp"), cell(r, "mc_half_pp"),
                              interval(r, "realized_p025_pp", "realized_p975_pp")]))
        case = "held-out rows" if count_key == "n_rows" else "eligible near-tie pairs"
        out.append(_table(f"primary-{endpoint}", f"Primary {label} contrasts, audit minus gp-IRT on anchors, "
                          f"32 items, publisher holdout. Support counts {case}. Group intervals are central 97.5\\% "
                          "linked publisher perturbation intervals. The MC half-width describes precision of the draw-averaged contrast. "
                          "Single-draw range is the central 95\\% of the contrasts across joint draws on these same fitted panels. "
                          "All differences and interval endpoints are in percentage points.", tabular("lrrrrr", rows, padding=4)))
    return "\n".join(out)


def influence_appendix(primary: dict) -> str:
    labels = {"largest": "Most rows", "most_influential_rmse": "Score influence",
              "most_influential_near_order_error": "Order influence"}
    rows = [line(["Deletion rule", "Publisher", "RMSE", "RMSE interval", "Near error", "Near interval", "Pairs"]), r"\midrule"]
    for why, label in labels.items():
        name = primary["deletion_publisher"][why]
        keyed = index(primary["deletion_assessments"][name], "endpoint", "benchmark")
        rmse, near = (keyed[(key, "MACRO")] for key in ("rmse", "near_order_error"))
        rows.append(line([label, tex(name), fmt(numeric(rmse, "estimate_pp"), signed=True),
                          interval(rmse, "expanded_lo_pp", "expanded_hi_pp"), fmt(numeric(near, "estimate_pp"), signed=True),
                          interval(near, "expanded_lo_pp", "expanded_hi_pp"), integer(near, "n_pairs")]))
    return _table("deletions", "Linked single-publisher deletions, at 32 items, without refitting. "
                  "Influence rules choose the largest absolute change in each macro point estimate. The same publisher can "
                  "appear under more than one rule. Both endpoints are audit minus gp-IRT on anchors (percentage points); "
                  "intervals show group perturbations expanded by their own MC half-width. Pairs excludes exact truth ties.",
                  tabular("llrrrrr", rows, padding=4))


def comparators_appendix(records: list[dict]) -> str:
    out = []
    for regime, (suite, labels) in REGIMES.items():
        supported = [("MACRO", "Equal-weight mean")] if regime != "row_random" else list(labels.items())
        selected = [r for r in records if r["regime"] == regime and count(r, "budget") == PRIMARY_BUDGET]
        keyed = index(selected, "benchmark", "method_b", "endpoint")
        rows = [line(["Comparator", "RMSE", "Group interval", "Near error", "Group interval"])]
        for bm, label in supported:
            tab_rows = rows[:] + [r"\midrule"]
            for m, name in METHODS.items():
                if m == "audit_joint":
                    continue
                score, near = (keyed[(bm, m, e)] for e in ("rmse", "near_order_error"))
                if score["method_a"] != "audit_joint" or near["method_a"] != "audit_joint":
                    raise ValueError("Pairwise secondary contrast has inconsistent leading method")
                tab_rows.append(line([tex(name), fmt(numeric(score, "estimate_pp"), signed=True),
                                      interval(score, "lo_pp", "hi_pp"), fmt(numeric(near, "estimate_pp"), signed=True),
                                      interval(near, "lo_pp", "hi_pp")]))
            groups = {"publisher": "publishers", "name_random": "normalized model IDs", "row_random": "archived rows"}[regime]
            out.append(_table(f"paired-{regime}-{bm}", f"Secondary paired comparisons, {tex(label)} ({tex(suite)}), 32 items. "
                              "Audit minus comparator (pp), with central 95\\% conditional perturbation intervals over "
                              f"{groups}. These are descriptive secondary contrasts, with no joint coverage claim.",
                              tabular("lrrrr", tab_rows, padding=6)))
    return "\n".join(out)


def identity_appendix(records: list[dict]) -> str:
    keyed = index([r for r in records if count(r, "budget") == PRIMARY_BUDGET], "regime", "benchmark")
    rows = [line(["Split", "Matrix", "Names", "RMSE: name eq.", "Near: name eq.", "Near: panel eq."]), r"\midrule"]
    for regime, label in (("publisher", "Publisher"), ("name_random", "Model-name"), ("lineage", "Name-derived lineage")):
        for bm, name in (*OPEN.items(), ("MACRO", "Equal-weight mean")):
            r = keyed[(regime, bm)]
            if bm == "MACRO":
                rows.append(r"\midrule")
            rows.append(line([label, tex(name), integer(r, "n_names"), *(fmt(numeric(r, key), signed=True)
                               for key in ("name_equal_rmse_delta_pp", "name_equal_near_delta_pp", "panel_equal_near_delta_pp"))]))
    return _table("identity", "Identity and panel-weight sensitivity, audit minus gp-IRT on anchors at 32 items. "
                  "Name-equal score weights split one unit over each normalized model name's repeated rows; pair weights are "
                  "products of endpoint weights for distinct-name pairs. Panel-equal order loss weights eligible panels equally "
                  "within each matrix. Names are within-matrix counts (summed for the macro). Root tags are name-derived, "
                  "not verified lineage. Estimator differences in percentage points.", tabular("llrrrr", rows, padding=4))


def sibling_appendix(records: list[dict]) -> str:
    keyed = index(records, "benchmark", "method")
    rows = [line(["Matrix", "Rows", "Near pairs", "Swapped rows", "RMSE", "Group interval", "Near error", "Group interval"]), r"\midrule"]
    for bm, name in (*OPEN.items(), ("MACRO", "Equal-weight mean")):
        r = keyed[(bm, "difference_in_differences_audit_minus_gpirt")]
        if bm == "MACRO":
            rows.append(r"\midrule")
        rows.append(line([tex(name), *(integer(r, key) for key in ("n_rows", "n_pairs", "n_swapped_source_row_appearances")),
                          fmt(numeric(r, "delta_rmse_pp"), signed=True), interval(r, "lo_rmse_pp", "hi_rmse_pp"),
                          fmt(numeric(r, "delta_near_error_pp"), signed=True), interval(r, "lo_near_error_pp", "hi_near_error_pp")]))
    return _table("sibling", "Matched publisher availability at 32 items. Changes compare sibling-present minus sibling-absent "
                  "at identical target matrices and rows, budgets and source sizes. The displayed interaction is the change for "
                  "the audit minus the change for gp-IRT on anchors (pp); intervals are paired central 95\\% publisher "
                  "perturbation intervals. This is not a verified family or time contrast.", tabular("lrrrrrrr", rows, padding=4))


def risk_appendix(rows: list[dict]) -> str:
    """Corresponding exact, realized and independent-risk numbers, not new estimates."""
    selected = [row for row in rows if row["regime"] == "publisher"
                and count(row, "budget") == PRIMARY_BUDGET
                and row["benchmark"] in OPEN and row["method"] in {"audit_lambda1", "audit_joint"}]
    keyed = index(selected, "benchmark", "endpoint", "method")
    out = []
    for endpoint, label in (("score", "scores"), ("near_gap", "near-tie gaps")):
        table_rows = [line(["Matrix", "Power", "Cases", "Core err.", "Exact var.", "Emp. var.",
                            "Emp. MSE", "Indep. var.", "Near err."]), r"\midrule"]
        for bm, bm_label in OPEN.items():
            for m, power in (("audit_lambda1", "Unit"), ("audit_joint", "Tuned")):
                r = keyed[(bm, endpoint, m)]
                table_rows.append(line([tex(bm_label), power, integer(r, "n_cases"),
                                        *(cell(r, k, 3) for k in ("core_bias2_pp2", "exact_audit_var_pp2",
                                            "empirical_var_pp2", "empirical_mse_pp2", "independent_var_pp2")),
                                        cell(r, "order_error_pp") if endpoint == "near_gap" else r"\textemdash{}"]))
        out.append(_table(f"risk-{endpoint}", f"Same-core risk for {label}, publisher holdout, 32 items. "
                          "Squared errors (err.), variances and mean squared errors (MSE) are in squared percentage points. "
                          "Near err. is realized near-tie order error in percentage points. "
                          "Independent variance applies the same counts without sharing draws between rows.",
                          tabular("ll" + "r" * 7, table_rows, padding=4)))
    table_rows = [line(["Matrix", "Pairs", "Gap sq. error", "Sum of score sq. errors", "Residual covariance",
                        r"Positive cov. (\%)"]), r"\midrule"]
    for bm, label in OPEN.items():
        r = keyed[(bm, "near_gap", "audit_joint")]
        table_rows.append(line([tex(label), integer(r, "n_cases"), *(cell(r, k, 3) for k in
                               ("core_bias2_pp2", "no_cancellation_bias2_pp2", "mean_covariance_pp2")),
                               cell(r, "positive_covariance_pct")]))
    out.append(_table("risk-cancellation", "Core-error cancellation and shared-audit covariance, publisher holdout, 32 items. "
                      "For the same eligible pairs, gap squared error uses the difference between the two core errors; the sum "
                      "of score squared errors omits their cross term. Residual covariance uses the tuned power and exact "
                      "finite-population variance weights. Values are squared percentage points except the counts and shares.",
                      tabular("lrrrrr", table_rows, padding=5)))
    return "\n".join(out)
