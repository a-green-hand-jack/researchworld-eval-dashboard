"""Format analysis-owned appendix summaries at native NeurIPS table size."""

from __future__ import annotations

from estimates import CONSERVATIVE, EXACT_PAIR, EXACT_REPLICATE
from tex_format import count_tex, escape, proportion_tex, time_ms_tex
from table_oracle import scientific_tex
from table_setup import rows_tex

POLICY_LABELS = {
    "always": "Always display", "split": "Split-half", "contrast_matched": "Contrast (match)",
    "contrast_coverage65": "Contrast (65%)", "margin_matched": "Raw margin (match)",
    "margin_coverage65": "Raw margin (65%)", "maxse_matched": "Max-SE (match)",
    "maxse_coverage65": "Max-SE (65%)", "random_match": "Random (match)",
    "verifier": "Membership adapt.", "verifier_signed": "Membership + sign",
}
METHOD_LABELS = {"permutation": "Antithetic", "kernel": "KernelSHAP", "wls": "WLS",
                 "leverage": "Leverage", "two_full_permutation": "Two full runs", "exact_access": "Exact access"}
STATE = {"demonstrated": "Yes", "miss": "No", "unresolved": "?"}


def body(headers, alignment, records):
    if len(headers) != len(alignment):
        raise ValueError("Table alignment and headers disagree")
    lines = ["% Generated from analysis exports by render.py and tables_results.py.",
             r"\begingroup", r"\small", rf"\begin{{tabular*}}{{\linewidth}}{{@{{\extracolsep{{\fill}}}}{alignment}@{{}}}}",
             r"\toprule", " & ".join(headers) + r" \\", r"\midrule"]
    for record in records:
        if isinstance(record, str):
            lines.append(rf"\multicolumn{{{len(headers)}}}{{@{{}}l}}{{\textbf{{{escape(record)}}}}} \\")
        else:
            if len(record) != len(headers):
                raise ValueError("Wrong number of cells in a table row")
            lines.append(" & ".join(record) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular*}", r"\endgroup", ""])


def pct(x, digits=2):
    return proportion_tex(float(x), digits=digits)


def pp(x, digits=2):
    value = float(x) * 100
    return f"{value:+.{digits}f}" if abs(value) >= 0.5*10**(-digits) else f"{0:.{digits}f}"


def ci(point, lo, hi, formatter=pct, mark=""):
    if point is None or point == "":
        return "n/a"
    bounds = "n/a" if lo is None or lo == "" else f"{formatter(lo)}, {formatter(hi)}"
    return f"{formatter(point)} [{bounds}]{mark}"


def inferred(summary, formatter=pct):
    if summary["status"] != "measured":
        return "n/a"
    fallback = r"\textsuperscript{*}" if summary["basis"] in {CONSERVATIVE, EXACT_PAIR, EXACT_REPLICATE} else ""
    return ci(*(summary[k] for k in ("estimate", "lo", "hi")), formatter, fallback)


def repeat_tables(fits, caps, grid, mode_counts, pair_counts, summary, modal_summary):
    pair_records, modal_records = [], []
    for dataset, model, label in fits:
        pair_records.append(label)
        modal_records.append(label)
        for p in caps:
            key = dataset, model, str(p)
            r = grid[key]
            n, a, w = pair_counts[key]
            mean_correct = float(r["agreement_estimate"]) - float(r["wrong_agree_estimate"])
            trio = [summary(r, metric, fallback_point=point, fallback_basis=EXACT_PAIR)
                    for metric, point in (("agreement", a/n), ("wrong_agree", w/n),
                                          ("wrong_given_agree", w/a if a else None))]
            pair_records.append([str(p), pct(mean_correct), *(inferred(s) for s in trio)])
            modal, ties = (summary(r, k, fallback_point=float(r[f"{k}_estimate"])) for k in ("mode_wrong", "mode_tie"))
            modal_records.append([str(p), inferred(modal), inferred(ties), pp(r["modal_minus_exact"]),
                                  inferred(modal_summary(r, mode_counts[key]), pp)])
    return (
        body(["Pairs", "Right (\\%)", "Agreement (\\%)", "Wrong agreement (\\%)", "Wrong $\\mid$ agree (\\%)"],
             "rrlll", pair_records),
        body(["Pairs", "Proxy wrong (\\%)", "Proxy ties (\\%)", "Seed avg. (pp)", "Proxy $-$ exact (pp)"],
             "rllrl", modal_records),
    )


def policies(d, m, caps, grid):
    records = []
    for p in caps:
        records.append(f"{p} antithetic pairs; n = {grid[d, m, str(p), 'always']['n']}")
        for key, label in POLICY_LABELS.items():
            r = grid[d, m, str(p), key]
            records.append([escape(label), r["ded_accepted"], r["ded_wrong"],
                            ci(r["ded_coverage"], r["ded_coverage_lo"], r["ded_coverage_hi"]),
                            ci(r["ded_risk"], r["ded_risk_lo"], r["ded_risk_hi"]), STATE[r["decision"]]])
    return body(["Policy", "Accepted", "Wrong", "Coverage (\\%)", "Risk (\\%)", "Pass?"], "lrrlll", records)


def policy_contrasts(d, m, caps, grid, contrast_grid, paired_summary):
    records = []
    for p in caps:
        pair = d, m, str(p)
        for j, target in enumerate(("contrast_matched", "contrast_coverage65", "margin_matched", "maxse_matched", "random_match")):
            r, policy, split = contrast_grid[(*pair, target)], grid[(*pair, target)], grid[(*pair, "split")]
            records.append([str(p) if j == 0 else "", escape(POLICY_LABELS[target]),
                            inferred(paired_summary(r, policy, split, "coverage"), pp),
                            inferred(paired_summary(r, policy, split, "risk"), pp),
                            "Yes" if r["comparable_coverage_superiority"] == "True" else "No"])
    return body(["Pairs", "Policy", "Coverage diff. (pp)", "Risk diff. (pp)", "Better?"], "rllll", records)


def row_fmt(value):
    return rows_tex(float(value)) if value else "--"


def ms(value):
    if not value:
        return "--"
    v = float(value)
    return time_ms_tex(1000*v) if v else "0"


def costs(d, m, caps, fields, cost, cap_q):
    records = []
    for p in (*caps, 0):
        methods = tuple(METHOD_LABELS)[:-1] if p else ("exact_access",)
        for j, method in enumerate(methods):
            r = cost[d, m, method, str(p)]
            q = (2 if method == "two_full_permutation" else 1)*cap_q(fields, p) if p else None
            records.append([str(p) if p and j == 0 else "", escape(METHOD_LABELS[method]),
                            count_tex(q) if q else "--", row_fmt(r["p50_unique_masks"]),
                            row_fmt(r["p50_rows"]), row_fmt(r["p95_rows"]),
                            f"{ms(r['p50_seconds'])} / {ms(r['p95_seconds'])}", ms(r["p50_setup_seconds"])])
    return body(["Pairs", "Method", "Booked", "Masks", "Rows", "Rows p95", "ms p50 / p95", "Setup ms"],
                "rlrrrrrr", records)


def tiers(fits, cost, c1):
    records = []
    for d, m, label in fits:
        records.append(label)
        for method in ("permutation", "kernel", "wls", "leverage"):
            anchor = cost[d, m, method, "8"]
            tier = anchor["pilot_tier_ms"].split(".")[0]
            selected = str(int(float(anchor["locked_tier_cap"]))) if anchor["locked_tier_cap"] else ""
            if not selected:
                records.append([escape(METHOD_LABELS[method]), tier, "None", "--", "--"])
                continue
            observed = cost[d, m, method, selected]
            r = c1[d, m, selected, method]
            records.append([escape(METHOD_LABELS[method]), tier, selected, ms(observed["p95_seconds"]),
                            ci(r["dedicated_rate"], r["dedicated_lo"], r["dedicated_hi"])])
    return body(["Method", "Pilot tier (ms)", "Locked pairs", "Test p95 (ms)", "Failure (\\%)"], "lrrrl", records)


def sensitivities(fits, caps, tol):
    records = []
    for d, m, label in fits:
        records.append(label)
        for p in caps:
            r = tol[d, m, str(p)]
            rates = [pct(r[k]) for k in ("signed_error", "unsigned_error", "tolerant_1pct", "tolerant_5pct")]
            records.append([str(p), *rates, f"{float(r['median_linf']):.4g}", f"{float(r['mean_linf']):.4g}"])
    return body(["Pairs", "Signed (\\%)", "Unsigned (\\%)", "1\\% IQR", "5\\% IQR", "Median $L_\\infty$", "Mean $L_\\infty$"],
                "rrrrrrr", records)


def score_sensitivity(result, first):
    n = int(result["cases"])
    if len(first) != n:
        raise ValueError("Score sensitivity counts do not match the prelocked subset")
    raw, prob = (sum(int(r[k]) for r in first) for k in ("raw_error", "prob_error"))
    delta = result["paired_difference_probability_minus_raw"]
    lo, hi = result["paired_difference_ci"]
    first_point = (prob - raw) / n
    if result["interval"].startswith("Bonferroni"):
        displayed = ci(first_point, lo, hi, pp, r"\textsuperscript{*}")
    else:
        displayed = ci(delta, lo, hi, pp)
    return body(["Measure", "Value"], "lr", [
        ["Raw-margin first-run failures", f"{raw}/{n}"],
        ["Probability first-run failures", f"{prob}/{n}"],
        ["Raw-margin seed-average failure (\\%)", pct(result["raw_seed_average_error"])],
        ["Probability seed-average failure (\\%)", pct(result["prob_seed_average_error"])],
        ["Seed-average difference (percentage points)", pp(delta)],
        ["Probability $-$ raw (percentage points)", displayed],
        ["Cases with changed exact signed set (\\%)", pct(result["exact_signed_set_change_fraction"])],
    ])


def verifier_tables(fits, caps, records_grid, c3, summary):
    levels, changes = [], []
    for d, m, label in fits:
        levels.append(label)
        changes.append(label)
        for p in caps:
            key = d, m, str(p)
            c = c3[(*key, "verifier")]
            records = {(target, measure): records_grid[(*key, target, measure)]
                       for target in ("exact", "modal") for measure in ("conditional", "joint")}
            if any(r["seed4_accepted"] != c["ded_accepted"] or r["n_cases"] != c["n"] for r in records.values()):
                raise ValueError("Unsigned risks and C3 coverage must use the same verifier subset")
            cells = []
            for target, measure in (("exact", "conditional"), ("modal", "conditional"),
                                    ("exact", "joint"), ("modal", "joint")):
                r = records[target, measure]
                s = summary(r, "", fallback_point=r["seed4_center"] or None)
                text = inferred(s)
                # Put bounds on their own line rather than reducing type size.
                if " [" in text:
                    point, rest = text.split(" [", 1)
                    text = rf"\shortstack[l]{{{point} \\ {{[{rest}}}}}"
                cells.append(text)
            levels.append([str(p), f"{c['ded_accepted']}/{c['n']}", *cells])
            exact, proxy = [records[t, "conditional"] for t in ("exact", "modal")]
            first = (float(proxy["seed4_center"]) - float(exact["seed4_center"])) \
                if proxy["seed4_center"] and exact["seed4_center"] else None
            delta = summary(c, "unsigned_mode_minus_exact", fallback_point=first, fallback_basis=CONSERVATIVE)
            changes.append([str(p), exact["seed4_wrong"], proxy["seed4_wrong"],
                            inferred(delta, pp), pp(c["unsigned_joint_mode_minus_exact"])])
    return (
        body(["Pairs", "Seed 4 accepted", "Exact risk (\\%)", "Proxy risk (\\%)", "Exact joint (\\%)", "Proxy joint (\\%)"],
             "rrllll", levels),
        body(["Pairs", "Exact wrong", "Proxy wrong", "Risk diff. (pp)", "Joint diff. (pp)"], "rrrll", changes),
    )


def comparator_repeat(d, m, caps, results):
    records = []
    for p in caps:
        for j, method in enumerate(("kernel", "wls", "leverage")):
            r = results[d, m, str(p), method]
            estimates = []
            for k in ("agreement", "wrong_agree", "wrong_given_agree"):
                first = r[f"{k}_method"] == "exact-dedicated-fallback"
                center = r[f"{k}_seed45_center"] if first else r[f"{k}_estimate"]
                estimates.append(ci(center, r[f"{k}_lo"], r[f"{k}_hi"], pct, r"\textsuperscript{*}" if first else ""))
            first = r["modal_difference_method"] == "exact-bonferroni-dedicated"
            modal = ci(r["modal_minus_exact_seed4" if first else "modal_minus_exact"],
                       r["modal_difference_lo"], r["modal_difference_hi"], pp,
                       r"\textsuperscript{*}" if first else "")
            # Five summary columns are legible using two-line interval cells.
            stacked = []
            for value in (*estimates, modal):
                if " [" in value:
                    point, rest = value.split(" [", 1)
                    value = rf"\shortstack[l]{{{point} \\ {{[{rest}}}}}"
                stacked.append(value)
            records.append([str(p) if j == 0 else "", escape(METHOD_LABELS[method]), *stacked])
    return body(["Pairs", "Method", "Agree (\\%)", "Wrong agree (\\%)", "Wrong $\\mid$ agree (\\%)", "Proxy $-$ exact (pp)"],
                "rlllll", records)


def margin_diagnostics(fits, caps, grid):
    records = []
    for d, m, label in fits:
        records.append(label)
        for p in caps:
            r = grid[d, m, str(p)]
            n, sufficient, uh, uw = map(int, (r[k] for k in ("n_cases", "seed4_sufficient", "seed4_unsafe_total", "seed4_unsafe_wrong")))
            if sufficient + uh != n:
                raise ValueError("Exact-margin partition does not cover every designated case")
            first_s = r["sufficient_interval"] == "exact-dedicated-fallback"
            first_u = r["unsafe_interval"] == "exact-dedicated-fallback"
            s = ci(sufficient/n if first_s else r["sufficient_fraction"], r["sufficient_lo"], r["sufficient_hi"],
                   pct, r"\textsuperscript{*}" if first_s else "")
            u = ci((uw/uh if uh else None) if first_u else r["unsafe_conditional_failure"],
                   r["unsafe_failure_lo"], r["unsafe_failure_hi"], pct, r"\textsuperscript{*}" if first_u else "")
            records.append([str(p), f"{r['wrong_sufficient']}/{count_tex(int(r['sufficient_attempts']))}", s, u])
    return body(["Pairs", "Wrong with $e<m^*$", "$e<m^*$ (\\%)", "Wrong given $e\\geq m^*$ (\\%)"], "rrll", records)


def test_oracle_checks(fits, audit, cohorts):
    records = []
    for d, m, label in fits:
        r = audit[f"{d}_{m}"]
        records.append([escape(label), count_tex(cohorts[d]["test"]), count_tex(r["boundary_ties_cases_at_P8"]),
                        count_tex(r["selected_zero_cases_at_P8"]), scientific_tex(r["oracle_max_efficiency_abs"])])
    return body(["Fit", "Cases", "Boundary ties", "Selected zero", "Max additivity residual"], "lrrrr", records)
