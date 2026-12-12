#!/usr/bin/env python3
"""Render main exhibits from the locked analysis CSVs, never from replay samples.

The analysis is the sole owner of aggregation, eligibility, and intervals.
Here every mark or cell is a keyed lookup, with checks of scope and subtraction.
"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from render_forest import render as forest, dump_json
from render_table import fmt, render as table
from study_layout import HELM, MATCHED, OPENLLM, WORKFLOWS, forest_layout, practical_axes, practical_rows

PUBLISHER = "publisher_openllm"
METHOD = "paired Student interval over independent replay bundles"
POPULATION = "OpenLLM benchmarks, held-out publisher folds on the fixed target roster"
BUNDLE = "complete independent replay bundle"
HONEST = "strat_crossfit"
AIPW = "aipw_equation"
SCORE = "score pp"
PAIR = "pair-loss pp"
SQUARED = "score pp²"
REGIMES = {PUBLISHER: ("publisher", OPENLLM), "row_openllm": ("openllm-row", OPENLLM), "row_helm": ("helm-row", HELM)}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    if value in (None, ""):
        return None
    f = float(value)
    need(math.isfinite(f), f"nonfinite result value: {value!r}")
    return f


def integer(value):
    f = number(value)
    need(f is None or f >= 0 and f.is_integer(), f"invalid support count: {value!r}")
    return None if f is None else int(f)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Export:
    def __init__(self, root, filename, key_fields):
        self.filename = filename
        self.path = root / filename
        self.fields = key_fields
        self.rows = {}
        with self.path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file, strict=True)
            names = reader.fieldnames or []
            need(len(set(names)) == len(names) and set(key_fields) <= set(names), f"{filename}: malformed header")
            for row in reader:
                need(None not in row and all(v is not None for v in row.values()), f"{filename}: malformed row")
                key = self.key(row)
                need(all(v != "" for v in key) and key not in self.rows, f"{filename}: empty or duplicate key {key}")
                self.rows[key] = row

    def key(self, row):
        return tuple(float(row[k]) if k == "level" else int(row[k]) if k == "k" else row[k]
                     for k in self.fields)

    def lookup(self, *key):
        try:
            return self.rows[key]
        except KeyError as exc:
            raise ValueError(f"{self.filename}: expected result missing for {dict(zip(self.fields, key))}") from exc

    def source_key(self, row, field="estimate"):
        return f"{self.filename}:" + "/".join(f"{k}={v}" for k, v in zip(self.fields, self.key(row))) + f"#{field}"


class Results:
    def __init__(self, directory, lock, revision, *, diagnostics=False, manifest=None):
        self.metrics = Export(directory, "metrics.csv", ("panel", "benchmark", "k", "arm", "endpoint", "level"))
        self.contrasts = Export(directory, "contrasts.csv", ("panel", "benchmark", "k", "contrast", "endpoint", "level"))
        self.bias_variance = Export(directory, "bias_variance.csv", ("panel", "benchmark", "k", "arm"))
        self.lock = json.loads(lock.read_text(encoding="utf-8"))
        need(revision.strip(), "a frozen analysis revision or release ID is required")
        inputs = [self.metrics, self.contrasts, self.bias_variance]
        if diagnostics:
            self.settings = Export(directory, "settings.csv", ("panel", "benchmark", "k", "fold"))
            self.rank_support = Export(directory, "rank_support.csv", ("panel", "benchmark", "k", "fold", "arm"))
            self.paired_rank_support = Export(directory, "paired_rank_support.csv", ("panel", "benchmark", "k", "fold", "contrast", "endpoint"))
            self.publisher = Export(directory, "publisher_sensitivity.csv", ("benchmark", "contrast", "endpoint"))
            self.pub_receipt = json.loads((directory / "publisher_receipt.json").read_text(encoding="utf-8"))
            inputs += [self.settings, self.rank_support, self.paired_rank_support, self.publisher]
        self.provenance = {"analysis_revision": revision, "lock_sha256": digest(lock), "results": {
            export.filename: digest(export.path) for export in inputs}}
        if diagnostics:
            self.provenance["results"]["publisher_receipt.json"] = digest(directory / "publisher_receipt.json")
        if manifest:
            expected = json.loads(manifest.read_text(encoding="utf-8"))
            need(expected["configuration_sha256"] == self.provenance["lock_sha256"] and
                 expected["results_revision"] == revision, "analysis lock/revision does not match delivery manifest")
            for name, sha in self.provenance["results"].items():
                need(expected["summary_sha256"][name] == sha, f"{name}: result differs from the delivery manifest")
        hashed = hashlib.sha256(json.dumps(self.provenance, sort_keys=True).encode()).hexdigest()
        self.snapshot = f"sha256:{hashed}"
        primary = self.lock["primary"]
        need((primary["panel"], primary["budget"], primary["candidate"], primary["reference"]) ==
             (PUBLISHER, 50, HONEST, AIPW), "display no longer matches the comparison lock")
        need((primary["mae_margin_pp"], primary["rank_margin_pair_loss_pp"]) == (0.5, 1.0),
             "display references no longer match the margins in the lock")

    def level(self, panel, benchmark, k, arm, endpoint):
        return self.metrics.lookup(panel, benchmark, k, arm, endpoint, 0.95)

    def contrast(self, panel, benchmark, k, contrast, endpoint, level, minuend, subtrahend):
        row = self.contrasts.lookup(panel, benchmark, k, contrast, endpoint, level)
        direction = float(row["sign_multiplier"])
        got = (row["first_arm"], row["second_arm"]) if direction == 1 else (row["second_arm"], row["first_arm"])
        need(direction in (-1, 1) and got == (minuend, subtrahend),
             f"{self.contrasts.source_key(row)}: incorrect ordered contrast {got}")
        value = number(row["estimate"])
        if value is not None:
            a = number(self.level(panel, benchmark, k, minuend, endpoint)["estimate"])
            b = number(self.level(panel, benchmark, k, subtrahend, endpoint)["estimate"])
            need(a is not None and b is not None and math.isclose(value, a - b, rel_tol=1e-9, abs_tol=1e-10),
                 f"{self.contrasts.source_key(row)}: paired effect does not agree with the same-support level check")
            n = integer(row["n_replays"])
            need(n == self.lock["replays"][panel][str(k)],
                 f"{self.contrasts.source_key(row)}: incomplete replay support ({n})")
        return row


def status(row):
    if number(row["estimate"]) is not None:
        return "measured"
    return row.get("status") or "undefined"


def mark(res, row, endpoint, series, point):
    state = status(row)
    key = res.contrasts.source_key(row)
    out = {"panel": endpoint, "series": series, "point": point, "snapshot": res.snapshot, "source_key": key}
    support = integer(row["n_folds"] if endpoint == "pair_loss" else row["n_rows"])
    if state != "measured":
        # Only label verified zero-support slices as structural.
        state = "no_support" if support == 0 and state in {"undefined", "no_support"} else state
        out.update(status="missing" if state == "undefined" else state, n_evaluated=support)
        return out
    out.update(status=state, estimate=number(row["estimate"]), lower=number(row["lo"]), upper=number(row["hi"]),
               n_independent=integer(row["n_replays"]), n_eligible=support, n_evaluated=support)
    return out


def series_meta(endpoint, points, contrast, level=0.95):
    unit = "eligible benchmark/fold cells" if endpoint == "pair_loss" else "scored benchmark/target rows"
    return {"quantity": "estimate", "points": [p["point"] for p in points], "contrast": contrast,
            "support": f"Independence is over complete replay bundles; support uses {unit} in each replay.",
            "interval": "ci", "scope": "pointwise", "level": level, "method": METHOD}


def practical(res):
    points = list(practical_rows())
    panels, marks = {}, []
    for endpoint, axis in practical_axes().items():
        panels[endpoint] = dict(axis, rows=points, population=POPULATION, independent_unit=BUNDLE, series={
            "primary": series_meta(endpoint, points, "AIPW equation loss minus honest cross-fit loss")})
        for item in points:
            benchmark, k = item["point"].rsplit("_", 1)
            row = res.contrast(PUBLISHER, benchmark, int(k), "primary", endpoint, 0.95, AIPW, HONEST)
            marks.append(mark(res, row, endpoint, "primary", item["point"]))
    return {"snapshot": res.snapshot, "layout": forest_layout(183), "panels": panels, "marks": marks}


def matched(res, components):
    points = [{"point": key + suffix, "label": label + f" · {setting}", "emphasis": key == "net_matched",
               "separator_before": bool(suffix) and key == "correction"}
              for suffix, setting in (("", "tuned"), ("_adaptive", "adaptive"))
              for key, (_, _, label) in MATCHED.items()]
    panels, marks = {}, []
    for endpoint, unit, title, xlabel in (("mse", SQUARED, "(a) Squared error", "MSE difference (score pp²)"),
                                         ("pair_loss", PAIR, "(b) Ranking error", "Pair-loss difference (pp)")):
        panels[endpoint] = {"title": title, "unit": unit, "xlabel": xlabel, "rows": points,
                            "population": POPULATION + "; all arms share one panel per fold and replay",
                            "independent_unit": BUNDLE, "show_labels": endpoint == "mse",
                            "references": [{"value": 0, "kind": "zero"}],
                            "series": {"matched": series_meta(endpoint, points,
                                "correction: reuse-half minus honest; fitting rule: reuse-all minus reuse-half; net: reuse-all minus honest")}}
        vals = {}
        for item in points:
            case = item["point"]
            suffix = "_adaptive" if case.endswith("_adaptive") else ""
            minuend, subtrahend, _ = MATCHED[case.removesuffix(suffix) if suffix else case]
            row = res.contrast(PUBLISHER, "macro", 50, case, endpoint, 0.95, minuend + suffix, subtrahend + suffix)
            marks.append(mark(res, row, endpoint, "matched", case))
            vals[case] = number(row["estimate"])
        for suffix in ("", "_adaptive"):
            a, b, c = (vals[key + suffix] for key in MATCHED)
            if all(v is not None for v in (a, b, c)):
                need(math.isclose(a + b, c, rel_tol=1e-9, abs_tol=1e-10), f"{endpoint}: matched effects do not add")
    comps = {(c["row"], c["column"]): c["estimate"] for c in components["cells"]}
    footer = {"title": "(c) Score-loss decomposition (score pp²)",
              "columns": [(0.00, "Setting and workflow", "left"), (0.57, "MSE", "right"),
                          (0.73, "Variance", "right"), (0.98, "Sq. bias est.", "right")],
              "body": [[r["label"], *(fmt(comps[r["id"], c["id"]], c["digits"]) for c in components["columns"])]
                       for r in components["rows"]]}
    return {"snapshot": res.snapshot, "layout": forest_layout(232), "panels": panels, "marks": marks,
            "footer_table": footer}


def column(id_, label, unit, group, direction="none", digits=2, **kwargs):
    return {"id": id_, "label": label, "unit": unit, "group": group, "direction": direction,
            "digits": digits, "format": "estimate", **kwargs}


LEVEL_COLUMNS = (
    column("mae", "MAE", SCORE, "Score error (pp)", "lower"),
    column("rmse", "RMSE", SCORE, "Score error (pp)", "lower"),
    column("bias", "Bias", SCORE, "Score error (pp)", signed=True),
    column("pair_loss", "Pair loss (pp)", PAIR, "Within-fold ranking", "lower"),
    column("spearman", "Spearman", "unitless", "Within-fold ranking", "higher", digits=3),
    column("kendall", "Kendall", "unitless", "Within-fold ranking", "higher", digits=3),
)


def cell(res, export, row, col, row_id, *, ci=False):
    state = status(row)
    out = {"row": row_id, "column": col["id"], "unit": col["unit"], "snapshot": res.snapshot,
           "source_key": export.source_key(row), "status": state,
           "support": {k: integer(row[k]) for k in ("n_replays", "n_rows", "n_folds") if k in row}}
    if state == "measured":
        out.update(estimate=number(row["estimate"]))
        if ci:
            out.update(lower=number(row["lo"]), upper=number(row["hi"]))
    else:
        out.update(reason=row.get("reason") or "Undefined estimate in the analysis result export; see rank support or run status.")
    return out


def workflow(res):
    rows = [{"id": arm, "label": label, "separator_before": arm == "srs"} for arm, label in WORKFLOWS.items()]
    cells = [cell(res, res.metrics, res.level(PUBLISHER, "macro", 50, arm, col["id"]), col, arm)
             for arm in WORKFLOWS for col in LEVEL_COLUMNS]
    return {"snapshot": res.snapshot, "stub": "Workflow", "rows": rows, "columns": LEVEL_COLUMNS, "cells": cells}


def primary_ci(res):
    cols = (column("mae", "MAE gain (score pp)", SCORE, "AIPW equation minus honest", format="estimate_ci", signed=True, digits=3),
            column("pair_loss", "Pair-loss gain (pp)", PAIR, "AIPW equation minus honest", format="estimate_ci", signed=True, digits=3))
    rows = [{"id": "95", "label": "95% marginal CI"}, {"id": "97.5", "label": "97.5% marginal CI"}]
    cells = []
    for row in rows:
        for col in cols:
            entry = res.contrast(PUBLISHER, "macro", 50, "primary", col["id"], float(row["id"]) / 100, AIPW, HONEST)
            cells.append(cell(res, res.contrasts, entry, col, row["id"], ci=True))
    return {"snapshot": res.snapshot, "stub": "Interval level", "rows": rows, "columns": cols, "cells": cells}


def decomposition(res):
    fields = (("mse_pp2", "MSE"), ("var_pp2", "Variance"), ("corrected_bias2_pp2", "Squared bias (est.)"))
    cols = [column(key, label, SQUARED, "Score-loss components (pp squared)",
                   digits=4 if key == "corrected_bias2_pp2" else 3) for key, label in fields]
    rows, cells = [], []
    for suffix, setting in (("", "Tuned"), ("_adaptive", "Adaptive")):
        for arm, label in ((HONEST, "honest"), ("same_panel_reuse_half", "reuse-half"), ("same_panel_reuse_all", "reuse-all")):
            row_id = arm + suffix
            rows.append({"id": row_id, "label": f"{setting} {label}",
                         "separator_before": bool(suffix) and arm == HONEST})
            entry = res.bias_variance.lookup(PUBLISHER, "macro", 50, row_id)
            mse, var, bias2 = (number(entry[metric]) for metric, _ in fields)
            need(all(v is not None for v in (mse, var, bias2)) and math.isclose(mse, var + bias2, rel_tol=1e-9, abs_tol=1e-10),
                 f"{res.bias_variance.source_key(entry, 'mse_pp2')}: invalid decomposition")
            for col in cols:
                cells.append({"row": row_id, "column": col["id"], "unit": col["unit"], "snapshot": res.snapshot,
                              "source_key": res.bias_variance.source_key(entry, col["id"]), "status": "measured",
                              "estimate": number(entry[col["id"]])})
    return {"snapshot": res.snapshot, "stub": "Setting and workflow", "rows": rows, "columns": cols, "cells": cells}


def supplemental_comparison(res, panel, endpoint):
    """One table per regime and endpoint; list all tasks and actually planned budgets."""
    unit = SCORE if endpoint == "mae" else PAIR
    endpoint_label = "MAE (score pp)" if endpoint == "mae" else "Pair loss (pp)"
    cols = (column("honest", "Honest", unit, endpoint_label, "lower"),
            column("aipw", "AIPW (equation)", unit, endpoint_label, "lower"),
            column("paired", "Gain [95% CI]", unit, "AIPW equation minus honest", format="estimate_ci", signed=True))
    _, labels = REGIMES[panel]
    benches = res.lock["benchmarks"][panel]
    need(set(benches) == labels.keys(), f"{panel}: benchmark labels differ from the locked grid")
    rows, cells = [], []
    for k in res.lock["budgets"][panel]:
        extra = {"macro_unpiloted": "Unpiloted macro", "macro_development_reused": "Dev.-reused macro"} if panel == "row_helm" else {}
        for benchmark in ["macro", *extra, *benches]:
            row_id = f"{benchmark}_{k}"
            display = {"macro": "Macro", **labels, **extra}[benchmark]
            rows.append({"id": row_id, "label": f"{k} · {display}", "separator_before": benchmark == "macro" and bool(rows)})
            for arm, col in ((HONEST, cols[0]), (AIPW, cols[1])):
                cells.append(cell(res, res.metrics, res.level(panel, benchmark, k, arm, endpoint), col, row_id))
            entry = res.contrast(panel, benchmark, k, "primary", endpoint, 0.95, AIPW, HONEST)
            cells.append(cell(res, res.contrasts, entry, cols[2], row_id, ci=True))
    return {"snapshot": res.snapshot, "stub": "Items · benchmark", "rows": rows, "columns": cols, "cells": cells}


def primary_diagnostics(res):
    folds = res.lock["folds"][PUBLISHER]
    benches = res.lock["benchmarks"][PUBLISHER]
    scope = [(PUBLISHER, b, 50, str(f)) for b in benches for f in folds]
    n_replays = res.lock["replays"][PUBLISHER]["50"]
    tunes = [res.settings.lookup(*key) for key in scope]
    lam = {str(w): sum(number(t["lam"]) == w for t in tunes) for w in (0, 0.5, 1)}
    need(sum(lam.values()) == len(scope), "unexpected tuned adaptive weight")
    ranks = [res.rank_support.lookup(*key, HONEST) for key in scope]
    valid = sum(integer(r["n_eligible"]) > 0 for r in ranks)
    rows = sum(integer(r["n_targets"]) for r in ranks)
    total_pairs = sum(integer(r["n_eligible"]) for r in ranks)
    support = {"n_benchmark_folds": len(scope), "eligible_rank_folds": valid,
               "n_target_benchmark_rows": rows, "n_truth_unequal_pairs_per_bundle": total_pairs,
               "n_truth_tied_pairs_per_bundle": sum(integer(r["n_truth_ties"]) for r in ranks),
               "n_independent_replay_bundles": n_replays, "lambda_source_fit_counts": lam,
               "correlations_defined_cell_replays": {}}
    for arm in WORKFLOWS:
        r = [res.rank_support.lookup(*key, arm) for key in scope]
        for other, focal in zip(r, ranks, strict=True):
            need(all(other[k] == focal[k] for k in ("n_targets", "n_replays", "n_eligible", "n_near", "n_far")),
                 f"{arm}: structural rank support changed across arms")
        support["correlations_defined_cell_replays"][arm] = {
            ep: sum(integer(x[f"n_defined_{ep}"]) for x in r) for ep in ("spearman", "kendall")}
    return support, ranks, scope


def rank_gap(res, ranks, scope):
    cols = (
        column("pairs", "Pairs", "eligible pairs per bundle", "Support", digits=0),
        column("folds", "Cells", "benchmark/fold cells", "Support", digits=0),
        column("honest", "Honest", PAIR, "Pair loss (pp)", "lower"),
        column("aipw", "AIPW (eq.)", PAIR, "Pair loss (pp)", "lower"),
        column("gain", "Gain [95% CI]", PAIR, "AIPW eq. minus honest", format="estimate_ci", signed=True, digits=4),
    )
    rows, cells = [], []
    for ep, key, label in (("pair_loss", "n_eligible", "All unequal"), ("near_loss", "n_near", "Up to 1 score pp"),
                            ("far_loss", "n_far", "Over 1 score pp")):
        rows.append({"id": ep, "label": label})
        pairs = sum(integer(r[key]) for r in ranks)
        eligible = sum(integer(r[key]) > 0 for r in ranks)
        good = sum(integer(res.paired_rank_support.lookup(*k, "primary", ep)["defined_replays"]) > 0 for k in scope)
        need(good == eligible, f"{ep}: structural and paired rank fold support differ")
        for col, count in zip(cols[:2], (pairs, eligible), strict=True):
            cells.append({"row": ep, "column": col["id"], "unit": col["unit"], "snapshot": res.snapshot,
                          "source_key": f"rank_support.csv:publisher_openllm/k=50/arm={HONEST}/sum_across_folds({key})"
                                        if col["id"] == "pairs" else f"paired_rank_support.csv:publisher_openllm/k=50/contrast=primary/endpoint={ep}/count_defined_cells",
                          "estimate": count, "status": "measured"})
        for col, arm in zip(cols[2:4], (HONEST, AIPW), strict=True):
            cells.append(cell(res, res.metrics, res.level(PUBLISHER, "macro", 50, arm, ep), col, ep))
        contrast = res.contrast(PUBLISHER, "macro", 50, "primary", ep, 0.95, AIPW, HONEST)
        cells.append(cell(res, res.contrasts, contrast, cols[-1], ep, ci=True))
    return {"snapshot": res.snapshot, "stub": "True score gap", "rows": rows, "columns": cols, "cells": cells}


def publisher_sensitivity(res):
    cols = [column(cid, label, unit, "Loss difference", signed=True, digits=3) for cid, label, unit in (
        ("mae", "MAE gain\n(score pp)", SCORE), ("pair_loss", "Pair-loss gain\n(pp)", PAIR),
        ("mse", "Matched MSE\n(score pp squared)", SQUARED))]
    rows, cells = [], []
    for ident, label in (("unweighted", "Unweighted"), ("exp_q025", "Exp. weights: 2.5th pct."),
                         ("exp_q500", "Exp. weights: median"), ("exp_q975", "Exp. weights: 97.5th pct."),
                         ("delete_largest", "Delete largest publisher"),
                         ("publisher_balanced", "Inverse occupancy weights")):
        rows.append({"id": ident, "label": label, "separator_before": ident == "delete_largest"})
        for c in cols:
            ckey = "net_matched" if c["id"] == "mse" else "primary"
            row = res.publisher.lookup("macro", ckey, c["id"])
            need(integer(row["exp_reweights"]) == res.lock["publisher_exp_reweights"], "unexpected reweight count")
            cells.append({"row": ident, "column": c["id"], "unit": c["unit"], "snapshot": res.snapshot,
                          "source_key": res.publisher.source_key(row, ident), "status": "measured",
                          "estimate": number(row[ident])})
    return {"snapshot": res.snapshot, "stub": "Publisher composition", "rows": rows, "columns": cols, "cells": cells}


def supplemental_controls(res):
    """Report full precision and paired uncertainty for the locked ablations."""
    specs = (
        ("fixed_auxiliary", "Stratified mean minus fixed proxy", "strat_mean", "fixed_mean_diff"),
        ("focal_vs_fixed", "Fixed proxy minus honest", "fixed_mean_diff", HONEST),
        ("stratification_matched", "Uniform minus stratified (matched)", "uniform_crossfit_matched", HONEST),
        ("stratification_tuned_workflow", "Uniform minus stratified (retuned)", "uniform_crossfit", HONEST),
        ("reciprocal_vs_one_way", "One audit direction minus reciprocal", "one_way_audit", HONEST),
        ("four_way_change", "Two-way minus four-way audit", HONEST, "strat_crossfit_four"),
    )
    cols = [column(ep, heading, unit, "Paired loss difference [95% CI]", digits=3, format="estimate_ci", signed=True)
            for ep, heading, unit in (("mae", "MAE (score pp)", SCORE), ("pair_loss", "Pair loss (pp)", PAIR))]
    rows = [{"id": key, "label": label, "separator_before": key == "reciprocal_vs_one_way"}
            for key, label, _, _ in specs]
    cells = [cell(res, res.contrasts, res.contrast(PUBLISHER, "macro", 50, key, col["id"], 0.95, first, second),
                  col, key, ci=True) for key, _, first, second in specs for col in cols]
    for result in cells:
        if (result["row"], result["column"]) == ("fixed_auxiliary", "pair_loss"):
            result["checked_zero_identity"] = True
    return {"snapshot": res.snapshot, "stub": "First method minus second", "rows": rows, "columns": cols, "cells": cells}


def output_table(spec, out, stem):
    tex, cells = table(spec)
    (out / f"{stem}.tex").write_text(tex, encoding="utf-8")
    dump_json(out / f"{stem}-cells.json", cells)


def output_plot(spec, out, stem):
    forest(spec, out, stem)
    dump_json(out / f"{stem}-source-keys.json", [
        {key: m[key] for key in ("panel", "series", "point", "source_key")} for m in spec["marks"]])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", required=True, type=Path)
    p.add_argument("--lock", required=True, type=Path)
    p.add_argument("--analysis-revision", required=True)
    p.add_argument("--manifest", type=Path, help="analysis's RESULT_REVISION.json for hash verification")
    p.add_argument("--out", required=True, type=Path, help="empty staging directory for clean generation")
    a = p.parse_args()
    res = Results(a.results, a.lock, a.analysis_revision, diagnostics=True, manifest=a.manifest)
    a.out.mkdir(parents=True, exist_ok=True)
    need(not list(a.out.iterdir()), "output directory must be empty")
    # Resolve all expected input keys before starting any rendering.
    diagnostics, ranks, scope = primary_diagnostics(res)
    components = decomposition(res)
    tables = {"main-workflows": workflow(res), "main-primary-effects": primary_ci(res),
              "matched-loss-components": components, "rank-gap": rank_gap(res, ranks, scope),
              "publisher-sensitivity": publisher_sensitivity(res), "matched-controls": supplemental_controls(res)}
    plots = {"practical-tradeoff": practical(res), "matched-mechanism": matched(res, components)}
    tables.update({f"{slug}-{metric}": supplemental_comparison(res, panel, endpoint)
                   for panel, (slug, _) in REGIMES.items()
                   for metric, endpoint in (("scores", "mae"), ("rank", "pair_loss"))})
    for stem, spec in tables.items():
        output_table(spec, a.out, stem)
    for stem, spec in plots.items():
        output_plot(spec, a.out, stem)
    bounded = res.contrast(PUBLISHER, "macro", 50, "primary", "clip_mae", 0.95, AIPW, HONEST)
    readouts = {"clipped_mae": {"source_key": res.contrasts.source_key(bounded), "unit": SCORE,
        "contrast": "AIPW equation minus honest; both final predictions clipped to [0,1] before scoring",
        "estimate": number(bounded["estimate"]), "lower": number(bounded["lo"]), "upper": number(bounded["hi"]),
        "n_independent": integer(bounded["n_replays"]), "interval_method": METHOD, "level": 0.95,
        "scope_note": "MAE sensitivity only; does not test ranks or extend exact unbiasedness to clipped scores."}}
    dump_json(a.out / "caption-facts.json", {"snapshot": res.snapshot, "primary": diagnostics,
                                           "publisher_sensitivity": res.pub_receipt,
                                           "secondary_replays_per_point": res.lock["replays"], "readouts": readouts})
    files = {p.name: digest(p) for p in sorted(a.out.iterdir())}
    dump_json(a.out / "exhibit-receipt.json", {"snapshot": res.snapshot, **res.provenance, "generated": files})


if __name__ == "__main__":
    main()
