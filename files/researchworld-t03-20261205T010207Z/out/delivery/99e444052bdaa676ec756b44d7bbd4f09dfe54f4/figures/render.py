"""Regenerate delivered exhibits from the analysis-owned test summaries and counts."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path

from estimates import CASE_RESAMPLE, CONSERVATIVE, EXACT_PAIR, EXACT_REPLICATE
from plot_c1 import DECISION_BASIS
import plot_c1
import plot_c2
import plot_c3
import plots_appendix
import table_c1
import table_setup
import tables_results

WIDTH_TEX_PT = 397.485
MIN_TYPE_TEX_PT = 9.0
CAPS = (2, 8, 24)
FIT_KEYS = (("german", "rf"), ("german", "gb"), ("acs", "rf"), ("acs", "gb"), ("acs", "mlp"))
FOCUS = ("acs", "gb", "8")
DATASETS = {"german": "German Credit", "acs": "ACSIncome-style"}
MODELS = {"rf": ("Random forest", "prob."), "gb": ("Boosted trees", "raw"), "mlp": ("MLP", "raw")}
METHODS = {
    "permutation": ("antithetic", "Antithetic permutations"),
    "kernel": ("kernel", "KernelSHAP (no L1)"),
    "wls": ("wls", "Kernel-sampling WLS"),
    "leverage": ("leverage", "Quota-fixed LeverageSHAP"),
}
POLICIES = {
    "always": ("always", "Always display"),
    "split": ("split_half", "Split-half agreement"),
    "contrast_matched": ("contrast_matched", "Contrast (matched)"),
    "contrast_coverage65": ("contrast_buffered", "Contrast (65% target)"),
    "random_match": ("random", "Random (matched)"),
    "margin_matched": ("raw_margin", "Raw margin (matched)"),
    "maxse_matched": ("coord_se", "Margin / max SE (matched)"),
    "verifier": ("membership", "Membership (adapted)"),
    "verifier_signed": ("membership_direction", "Membership + sign"),
}
MAIN_POLICIES = ("always", "split", "contrast_matched", "contrast_coverage65", "verifier")


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, mode="rt", encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def index(records, keys):
    result = {}
    for r in records:
        key = tuple(r[k] for k in keys)
        if key in result:
            raise ValueError(f"Duplicate export key: {key}")
        result[key] = r
    return result


def missing(reason, status="undefined"):
    return dict(status=status, reason=reason)


def interval(estimate, lo, hi, basis):
    return dict(status="measured", estimate=float(estimate), lo=float(lo), hi=float(hi), basis=basis)


def summary(row, prefix, *, fallback_point=None, fallback_basis=EXACT_REPLICATE):
    stem = f"{prefix}_" if prefix else ""
    point, lo, hi, method = (row[f"{stem}{k}"] for k in ("estimate", "lo", "hi", "interval_method"))
    if not point:
        return missing(method or "No finite point estimate")
    if method == "case-bootstrap":
        return interval(point, lo, hi, CASE_RESAMPLE)
    if method in {"exact-dedicated-fallback", "exact-bonferroni-fallback"} and fallback_point is not None:
        return interval(fallback_point, lo, hi, fallback_basis)
    return dict(status="measured", estimate=float(point), lo=None, hi=None,
                basis=CASE_RESAMPLE, interval_reason=method or "No finite interval")


def cap_q(fields, pair_count):
    return 2 + 2 * (fields - 1) * int(pair_count)


def fit_label(dataset, model):
    short = {"rf": "RF (probability)", "gb": "GB (raw margin)", "mlp": "MLP (raw score)"}
    return f"{DATASETS[dataset]}\n{short[model]}"


def c1_view(summaries, cohorts):
    grid = index(rows(summaries / "c1.csv"), ("dataset", "model", "cap", "estimator"))
    fits, caps, results = [], [], []
    for dataset, model in FIT_KEYS:
        fits.append(dict(id=f"{dataset}_{model}", label=fit_label(dataset, model), test_n=cohorts[dataset]["test"]))
    for p in CAPS:
        caps.append(dict(id=str(p), label=f"{p}-pair cap",
                         booked_masks_by_fit={f"{d}_{m}": cap_q(len(cohorts[d]["fields"]), p) for d, m in FIT_KEYS}))
        for dataset, model in FIT_KEYS:
            for method, (ident, _) in METHODS.items():
                row = grid.pop((dataset, model, str(p), method))
                n, wrong, nonemission, failures = map(int, (row[k] for k in ("n", "wrong", "nonemission", "failures")))
                if failures != wrong + nonemission:
                    raise ValueError("The C1 loss partition does not reconcile")
                results.append(dict(fit=f"{dataset}_{model}", cap=str(p), method=ident, status="measured",
                                    n=n, wrong=wrong, not_emitted=nonemission, estimate=float(row["dedicated_rate"]),
                                    lo=float(row["dedicated_lo"]), hi=float(row["dedicated_hi"]),
                                    decision=row["decision"], seed_average=summary(row, "")))
    if grid:
        raise ValueError(f"Additional C1 cells not accounted for: {list(grid)}")
    return dict(source="results/summaries/c1.csv; summarize.py C1 groupby, cp, interval", basis=DECISION_BASIS,
                reference=.10, fits=fits, caps=caps, methods=[dict(id=i, label=l) for i, l in METHODS.values()],
                focus=dict(fit="acs_gb", cap="8", method="antithetic"), results=results)


def binary(text):
    number = float(text)
    if number not in {0.0, 1.0}:
        raise ValueError(f"Nonbinary outcome {text!r}")
    return int(number)


def signed_mode_counts(exports):
    counts = defaultdict(lambda: [0, 0, 0])
    for r in rows(exports / "requests.csv.gz"):
        if r["estimator"] != "permutation" or r["replicate"] != "4":
            continue
        if not binary(r["emitted"]) or not r["modal_error"]:
            raise ValueError("Check common support before displaying modal-minus-exact risk")
        key = r["dataset"], r["model"], r["cap"]
        counts[key][0] += 1
        counts[key][1] += binary(r["modal_error"])
        counts[key][2] += binary(r["signed_error"])
    return counts


def pair_counts(exports):
    counts = defaultdict(lambda: [0, 0, 0])
    for r in rows(exports / "diagnostics.csv.gz"):
        key = r["dataset"], r["model"], r["cap"]
        counts[key][0] += 1
        counts[key][1] += int(r["agreement_seed45"])
        counts[key][2] += int(r["wrong_agree_seed45"])
    return counts


def modal_summary(r, counts):
    note = r["modal_difference_note"]
    point = float(r["modal_minus_exact"])
    if note == "exact Bonferroni marginal fallback":
        n, modal_wrong, exact_wrong = counts
        if n != int(r["n"]):
            raise ValueError("Mismatched modal and exact comparison support")
        point = (modal_wrong - exact_wrong) / n
        basis = CONSERVATIVE
    elif note == "case bootstrap":
        basis = CASE_RESAMPLE
    else:
        raise ValueError(f"Unknown signed modal contrast basis: {note}")
    return interval(point, r["modal_minus_exact_lo"], r["modal_minus_exact_hi"], basis)


def c2_view(grid, modal_counts, pairs, p="8"):
    fits = []
    for d, m in FIT_KEYS:
        key = d, m, p
        r = grid[key]
        n, a, w = pairs[key]
        if n != int(r["n"]):
            raise ValueError("Mismatched full-run pair support")
        risk = summary(r, "wrong_given_agree", fallback_point=(w / a if a else None), fallback_basis=EXACT_PAIR)
        fits.append(dict(id=f"{d}_{m}", label=fit_label(d, m), status="measured", n=n,
                         a=float(r["agreement_estimate"]), w=float(r["wrong_agree_estimate"]),
                         conditional_risk=risk, modal_delta=modal_summary(r, modal_counts[key])))
    return dict(source="results/summaries/c2.csv and results/exports/{requests,diagnostics}.csv.gz; summarize.py C2 loop",
                setting=f"Antithetic permutations; each full run has {p} pairs", fits=fits)


def policy_view(r, mapped):
    ident, label = mapped
    coverage = interval(r["ded_coverage"], r["ded_coverage_lo"], r["ded_coverage_hi"], EXACT_REPLICATE)
    accepted = int(r["ded_accepted"])
    risk = interval(r["ded_risk"], r["ded_risk_lo"], r["ded_risk_hi"], EXACT_REPLICATE) if accepted \
        else missing("No designated-seed accepted requests")
    return dict(id=ident, label=label, status="measured", accepted=accepted, wrong=int(r["ded_wrong"]),
                coverage=coverage, risk=risk, decision=r["decision"])


def paired_summary(contrast, policy, split, metric):
    first, comparator = policy[f"ded_{metric}"], split[f"ded_{metric}"]
    point = float(first) - float(comparator) if first and comparator else None
    return summary(contrast, f"{metric}_difference", fallback_point=point, fallback_basis=CONSERVATIVE)


def curves_index(summaries):
    grouped = defaultdict(dict)
    for r in rows(summaries / "curves.csv"):
        if r["interpretation"] != "descriptive test threshold; not locked policy":
            raise ValueError("Cannot treat a policy operating point as a threshold sweep")
        coverage = float(r["coverage"])
        if not coverage:
            if r["risk"]:
                raise ValueError("Risk must be undefined at zero coverage")
            continue
        key = r["dataset"], r["model"], r["cap"], r["metric"]
        risk = float(r["risk"])
        if (prev := grouped[key].get(coverage)) is not None and prev != risk:
            raise ValueError("Risk sweep has ambiguous coverage ties")
        grouped[key][coverage] = risk
    return {k: sorted(v.items()) for k, v in grouped.items()}


def c3_view(grid, contrasts, curves, key=FOCUS, selected=MAIN_POLICIES):
    split = grid[(*key, "split")]
    matched = grid[(*key, "contrast_matched")]
    contrast = contrasts[(*key, "contrast_matched")]
    policies = [policy_view(grid[(*key, k)], POLICIES[k]) for k in selected]
    return dict(source="results/summaries/{c3,contrasts,curves}.csv; summarize.py and supplement.py C3 outputs",
                setting=f"{fit_label(*key[:2])}, {key[2]} antithetic pairs", test_n=int(split["n"]),
                targets=dict(coverage=.5, risk=.10, max_coverage_gap=.05), policies=policies,
                contrast_matched_minus_split_half={k: paired_summary(contrast, matched, split, k)
                                                   for k in ("risk", "coverage")},
                contrast_curve=curves[(*key, "contrast")])


def setup_view(summaries, cohorts, cost):
    setup = index(rows(summaries / "setup.csv"), ("dataset", "model"))
    result = []
    for dataset, co in cohorts.items():
        fits = []
        for d, m in FIT_KEYS:
            if d != dataset:
                continue
            r = setup[d, m]
            l = cost[d, m, "permutation", "8"]
            if int(r["n"]) != co["test"] or any(int(r[f"{k}_n"]) != co[k] for k in ("fit", "cal", "test")):
                raise ValueError("Setup and held-out counts do not match the locked cohort")
            name, score = MODELS[m]
            fits.append(dict(id=f"{d}_{m}", model=name, score=score,
                             predictive=dict(status="measured", auroc=float(r["AUROC"]),
                                             balanced_accuracy=float(r["balanced_accuracy"])),
                             cost=dict(status="measured", booked_masks=cap_q(len(co["fields"]), 8),
                                       n_timed=int(l["n"]), rows_p50=float(l["p50_rows"]),
                                       ms_p50=1000*float(l["p50_seconds"]), ms_p95=1000*float(l["p95_seconds"]))))
        result.append(dict(label=DATASETS[dataset], fields=len(co["fields"]), fit_n=co["fit"],
                           cal_n=co["cal"], test_n=co["test"], fits=fits))
    return dict(setup_source="results/summaries/setup.csv; setup_metrics.py test metrics", cohorts=result,
                timing_source="results/summaries/cost.csv; latency.py and supplement.py",
                prediction_basis=table_setup.PREDICTION_BASIS, timing_basis=table_setup.TIMING_BASIS)


def margin_points(exports):
    keys = ("dataset", "model", "cap")
    exact = {r["case"]: float(r["reference_margin"]) for r in rows(exports / "diagnostics.csv.gz")
             if tuple(r[k] for k in keys) == FOCUS}
    points = {}
    for r in rows(exports / "requests.csv.gz"):
        if (r["estimator"], r["replicate"]) != ("permutation", "4") or tuple(r[k] for k in keys) != FOCUS:
            continue
        case = r["case"]
        if case in points or not binary(r["emitted"]):
            raise ValueError("Check the focal mechanism sample before rendering it")
        points[case] = exact[case], float(r["linf"]), binary(r["signed_error"])
    if exact.keys() != points.keys():
        raise ValueError("Incomplete join of exact margins to focal first-run approximations")
    return list(points.values())


def appendix(analysis, output, cohorts, c2, mode, pairs, c3, contrasts, curves, cost):
    summaries = analysis / "results" / "summaries"
    exports = analysis / "results" / "exports"
    target = output / "appendix"
    fits = [(d, m, fit_label(d, m).replace("\n", ", ")) for d, m in FIT_KEYS]
    repeated, modal = tables_results.repeat_tables(fits, CAPS, c2, mode, pairs, summary, modal_summary)
    write_table(target / "repeat_grid.tex", repeated)
    write_table(target / "modal_grid.tex", modal)
    comparator = index(rows(summaries / "comparator_c2.csv"), ("dataset", "model", "cap", "estimator"))
    unsigned = index(rows(summaries / "verifier_unsigned.csv"), ("dataset", "model", "cap", "target", "measure"))
    verifier, verifier_delta = tables_results.verifier_tables(fits, CAPS, unsigned, c3, summary)
    write_table(target / "verifier_unsigned.tex", verifier)
    write_table(target / "verifier_difference.tex", verifier_delta)
    margin = index(rows(summaries / "margin_diagnostics.csv"), ("dataset", "model", "cap"))
    write_table(target / "margin_diagnostics.tex", tables_results.margin_diagnostics(fits, CAPS, margin))
    for d, m in FIT_KEYS:
        fields = len(cohorts[d]["fields"])
        write_table(target / f"policy_grid-{d}_{m}.tex", tables_results.policies(d, m, CAPS, c3))
        write_table(target / f"contrast_grid-{d}_{m}.tex",
                    tables_results.policy_contrasts(d, m, CAPS, c3, contrasts, paired_summary))
        write_table(target / f"cost_grid-{d}_{m}.tex", tables_results.costs(d, m, CAPS, fields, cost, cap_q))
        write_table(target / f"comparator_repeat-{d}_{m}.tex", tables_results.comparator_repeat(d, m, CAPS, comparator))
    c1 = index(rows(summaries / "c1.csv"), ("dataset", "model", "cap", "estimator"))
    write_table(target / "latency_tiers.tex", tables_results.tiers(fits, cost, c1))
    tol = index(rows(summaries / "tolerance.csv"), ("dataset", "model", "cap"))
    write_table(target / "sensitivities.tex", tables_results.sensitivities(fits, CAPS, tol))
    score_scale = json.loads((summaries / "score_scale.json").read_text(encoding="utf-8"))
    first = [r for r in rows(exports / "score_scale.csv.gz") if r["replicate"] == "4"]
    write_table(target / "score_scale.tex", tables_results.score_sensitivity(score_scale, first))
    audit = json.loads((summaries / "audit.json").read_text(encoding="utf-8"))
    write_table(target / "oracle_diagnostics.tex", tables_results.test_oracle_checks(fits, audit, cohorts))
    plots_appendix.risk_grid(curves, [(d, m, fit_label(d, m)) for d, m in FIT_KEYS], CAPS,
                             target / "risk_coverage_grid.pdf", WIDTH_TEX_PT, MIN_TYPE_TEX_PT)
    plots_appendix.margin_error(margin_points(exports), target / "margin_error.pdf", WIDTH_TEX_PT, MIN_TYPE_TEX_PT)


def write_table(destination, text):
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")


def render(analysis, output):
    summaries = analysis / "results" / "summaries"
    exports = analysis / "results" / "exports"
    cohorts = json.loads((analysis / "lock" / "cohorts.json").read_text(encoding="utf-8"))
    c1 = c1_view(summaries, cohorts)
    plot_c1.plot(c1, output / "main/one_shot.pdf", WIDTH_TEX_PT, MIN_TYPE_TEX_PT)
    for d, m in FIT_KEYS:
        ident = f"{d}_{m}"
        write_table(output / f"appendix/one_shot_grid-{ident}.tex", table_c1.tabular(c1, ident))

    c2 = index(rows(summaries / "c2.csv"), ("dataset", "model", "cap"))
    mode, pair = signed_mode_counts(exports), pair_counts(exports)
    plot_c2.plot(c2_view(c2, mode, pair), output / "main/repeatability.pdf", WIDTH_TEX_PT, MIN_TYPE_TEX_PT)

    c3 = index(rows(summaries / "c3.csv"), ("dataset", "model", "cap", "policy"))
    contrasts = index(rows(summaries / "contrasts.csv"), ("dataset", "model", "cap", "policy"))
    curves = curves_index(summaries)
    plot_c3.plot(c3_view(c3, contrasts, curves), output / "main/selective_display.pdf", WIDTH_TEX_PT, MIN_TYPE_TEX_PT)
    cost = index(rows(summaries / "cost.csv"), ("dataset", "model", "method", "cap"))
    write_table(output / "main/setup_cost.tex", table_setup.tabular(setup_view(summaries, cohorts, cost)))
    appendix(analysis, output, cohorts, c2, mode, pair, c3, contrasts, curves, cost)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, default=Path("analysis"))
    parser.add_argument("--output", type=Path, default=Path("figures"))
    args = parser.parse_args()
    render(args.analysis, args.output)


if __name__ == "__main__":
    main()
