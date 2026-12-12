#!/usr/bin/env python3
"""Project validated analysis summaries into manuscript displays (no refitting)."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from check_pdf import check_pdf
from render import DRAW, plt, style
from table import DASH, controlled, estimate, fragment, num, support, text

LABEL = {"mteb": "MTEB embeddings", "oll": "Open LLM Leaderboard v2"}
LOCK_K = {"mteb": 4, "oll": 2}
METHOD = {
    "none": "No queries: mean", "median": "No queries: median", "random": "Random",
    "pooled": "Pooled variance", "central": "Correlation ranking", "diverse": "Task diversity",
    "mask_row": "Historical row mean", "transfer_mean": "Historical family mean",
    "transfer_tail": "Historical family tail", "pooled_lowrank": "Pooled + low rank",
    "transfer_tail_lowrank": "Family tail + low rank", "pooled_rankone": "Pooled + rank one",
    "transfer_tail_rankone": "Family tail + rank one", "tail_no_query_same_cells": "No query, same cells",
}
MAIN = ("none", "random", "pooled", "mask_row", "transfer_mean", "transfer_tail",
        "pooled_lowrank", "transfer_tail_lowrank")
CONTRAST = {
    "none_minus_random": "No-query mean minus random",
    "random_minus_tail": "Random minus family tail",
    "h2_row_minus_family": "Row mean minus family mean",
    "h2_mean_minus_tail": "Family mean minus family tail",
    "pooled_minus_tail": "Pooled minus family tail (covariance)",
    "pooled_minus_tail_lowrank": "Pooled minus family tail (low rank)",
    "pooled_minus_mask_row": "Pooled minus historical row mean",
    "random_minus_mask_row": "Random minus historical row mean",
    "pooled_cov_minus_lowrank": "Pooled: covariance minus low rank",
    "transfer_tail_cov_minus_lowrank": "Family tail: covariance minus low rank",
    "pooled_cov_minus_rankone": "Pooled: covariance minus rank one",
    "transfer_tail_cov_minus_rankone": "Family tail: covariance minus rank one",
    "pooled_minus_tail_rankone": "Pooled minus family tail (rank one)",
    "median_minus_transfer_tail": "No-query median minus family tail",
}


def read_csv(src, key):
    with (src / f"{key}.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "dataset" not in reader.fieldnames:
            raise ValueError(f"invalid {key}.csv schema (materialize the Git LFS files first)")
        return list(reader)


def select(rows, **keys):
    return [r for r in rows if all(r[k] == str(v) for k, v in keys.items())]


def one(rows, **keys):
    matched = select(rows, **keys)
    if len(matched) != 1:
        raise ValueError(f"expected one row matching {keys}, found {len(matched)}")
    return matched[0]


def f(r, key):
    return float(r[key]) if r[key] != "" else None


def stats(row, center, lo, hi, *, descriptive=False):
    e, l, u = (f(row, k) for k in (center, lo, hi))
    if (l is None) != (u is None):
        raise ValueError(f"only one interval limit supplied: {row}")
    return None if e is None else {"estimate": e, "interval": None if descriptive or l is None else [l, u]}


def effect(row):
    return stats(row, "estimate", "lo", "hi")


class Build:
    def __init__(self, src, out):
        self.out = out
        self.out.mkdir(parents=True, exist_ok=True)
        self.curves, self.contrasts, self.budget, self.decisions, self.gain, self.folds, self.inner = (
            read_csv(src, key) for key in ("curves", "contrasts", "budget", "budget_decisions", "gain", "folds", "inner_folds"))
        self.availability, self.avail_contrasts = (read_csv(src, key) for key in
                                                   ("availability_diagnostic", "availability_contrasts"))
        self.operational_review, self.diversity_review = (read_csv(src, key) for key in
                                                          ("review_operational_comparators", "review_diversity_contrasts"))
        self.cohorts, self.synthetic = (json.loads((src / f"{key}.json").read_text(encoding="utf-8"))
                                        for key in ("cohort", "synthetic"))
        style(9)

    def pdf(self, name, kind, source, **projection):
        path = self.out / f"{name}.pdf"
        fig = DRAW[kind](projection, 5.5, 9)
        fig.savefig(path, metadata={"CreationDate": None, "ModDate": None, "Subject": source})
        plt.close(fig)
        check_pdf(path, 5.5, 8)

    def tex(self, name, source, data):
        (self.out / f"{name}.tex").write_text(f"% Source: {source}\n{data}", encoding="utf-8")

    def f1(self, dataset):
        k = LOCK_K[dataset]
        effects = {key: effect(one(self.contrasts, variant=dataset, replay="common", metric="mae", k=k,
                                   contrast=endpoint))
                   for key, endpoint in (("row", "h1_row_gain"), ("blocked", "h1_blocked_gain"),
                                         ("interaction", "h1_interaction"))}
        name = "f1-portability" if dataset == "mteb" else "oll-portability"
        self.pdf(name, "portability", f"analysis/results/contrasts.csv: {dataset} common MAE H1 k={k}",
                 cohort_label=LABEL[dataset], k=k, effects=effects)

    def common_curves(self, dataset):
        series = {}
        for regime in ("row", "blocked"):
            endpoints = dict(variant=dataset, replay="common", regime=regime)
            zero = f(one(self.curves, method="none", k=0, **endpoints), "mae")
            methods = ("random", "pooled") if regime == "row" else ("random", "pooled", "mask_row", "transfer_tail")
            series[regime] = {METHOD[m]: [(0, zero)] + sorted((int(r["k"]), f(r, "mae"))
                              for r in select(self.curves, method=m, **endpoints)) for m in methods}
        self.pdf(f"{dataset}-common-curves", "common_curves",
                 f"analysis/results/curves.csv: {dataset} primary common-target MAE by attempted k, zero replicates mean",
                 cohort_label=f"{LABEL[dataset]}  |  Fixed recorded targets", **series)

    def f3(self, dataset):
        records = sorted(select(self.budget, variant=dataset, replay="operational", regime="blocked"),
                         key=lambda r: int(r["k"]))
        ds = sorted(select(self.decisions, variant=dataset, regime="blocked", policy="transfer_tail"),
                    key=lambda r: float(r["margin"]))
        if not ds or len({r["tested_k"] for r in ds}) != 1:
            raise ValueError(f"inconsistent decision grid: {dataset}")
        levels = [float(r["margin"]) for r in ds]
        first = next((int(r["first_k"]) for r in ds if r["margin"] == "5" and r["first_k"]), None)
        grid = [int(k) for k in ds[0]["tested_k"].split(",")]
        if grid != [int(r["k"]) for r in records]:
            raise ValueError(f"decision grid disagrees with plotted budgets: {dataset}")
        rows = []
        for r in records:
            k = int(r["k"])
            if r["method"] != ("none" if k == 0 else "transfer_tail"):
                raise ValueError(f"unexpected operational policy: {r['method']}")
            rows.append({"k": k, "mae": f(r, "mae"),
                         "upper": f(r, "simul_upper") if r["eligible_band"] == "True" else None,
                         "matched_noquery_mae": f(r, "no_query_same_cells_mae"),
                         "mean_returned": f(r, "returned_per_row_episode"),
                         "cell_episode_fraction": f(r, "cell_episode_fraction"),
                         "tail_mae": f(r, "tail_mae"), "episodes": int(r["prediction_cell_episodes"]),
                         **{col: int(r[col]) for col in ("tasks", "cells", "rows", "families")}})
        prefix = "f3" if dataset == "mteb" else "oll"
        source = f"analysis/results/budget.csv, budget_decisions.csv: {dataset} blocked family-tail policy"
        self.pdf(f"{prefix}-budget", "budget", source, cohort_label=LABEL[dataset], policy_label="Family-tail panel",
                 tolerances=levels, budgets=rows, first_crossing_k=first)
        self.tex(f"{prefix}-support", source, support({"budgets": rows, "extended": True}))

    def operational_comparators(self):
        """Descriptive all-roster losses, on each policy's own recorded targets."""
        blocks = []
        for d, grid in (("mteb", (8, 12)), ("oll", (2, 5))):
            rows = []
            methods = [(k, m) for k in grid for m in ("transfer_tail", "pooled", "random")]
            if d == "mteb":
                methods.append((6, "pooled_lowrank"))
            for k, m in methods:
                r = one(self.operational_review, dataset=d, replay="operational", regime="blocked", method=m, k=k)
                repeats = int(r["panel_repeats"])
                if repeats != (32 if m == "random" else 1) or int(r["n_seeds"]) != 3:
                    raise ValueError(f"unexpected operational support convention: {d}/{m}/{k}")
                # The scorer provides seed-pooled episode support per draw, not the raw sum
                # over all 32 random draws; counts of unique cells/tasks are still unions.
                n = f(r, "target_episodes_per_panel_draw")
                n_display = f"{int(n):,}" if n.is_integer() else f"{n:,.1f}"
                label = {"random": "Random (mean over draws)", "pooled_lowrank": "Pooled + tuned low rank"}.get(m, METHOD[m])
                rows.append([str(k), label, num(f(r, "mae"), 3), n_display, f"{int(r['cells_union']):,}", r["tasks_union"]])
            blocks.append((LABEL[d], rows))
        self.tex("operational-comparators", "analysis/results/review_operational_comparators.csv: selected primary blocked "
                 "operational budgets; target episodes per panel draw (all 3 seeds)",
                 fragment("rlrrrr", ["$k$", "Panel", "Macro MAE", "Target episodes", "Unique cells", "Unique tasks"], blocks))

    def diversity_controls(self):
        params = dict(dataset="mteb", regime="blocked", replay="common", k=LOCK_K["mteb"])
        rows = []
        for method, label in (("transfer_tail", "Diversity minus family tail"),
                              ("mask_row", "Diversity minus historical row mean")):
            m, t = (one(self.diversity_review, method_first="diverse", method_second=method, metric=metric, **params)
                    for metric in ("mae", "tail_mae"))
            rows.append([label, estimate(effect(m), 3, signed=True), estimate(effect(t), 3, signed=True)])
        median = one(self.contrasts, variant="mteb", replay="common", contrast="median_minus_random", metric="mae", k=LOCK_K["mteb"])
        rows.append(["No-query median minus random", estimate(effect(median), 3, signed=True), DASH])
        self.tex("diversity-controls", "analysis/results/review_diversity_contrasts.csv and contrasts.csv: paired MTEB fixed-target controls",
                 fragment("lrr", ["Contrast", "Macro MAE gain", "Tail MAE gain"], [(None, rows)]))

    def t1(self, dataset, *, extended=False):
        k = LOCK_K[dataset]
        methods = [m for m in METHOD if m != "tail_no_query_same_cells"] if extended else MAIN
        polys = []
        for m in methods:
            r = one(self.curves, variant=dataset, replay="common", regime="blocked", method=m,
                    k=0 if m in {"none", "median"} else k)
            polys.append({"label": METHOD[m], "macro": stats(r, "mae", "mae_lo", "mae_hi"),
                          "tail": stats(r, "tail_mae", "tail_lo", "tail_hi", descriptive=r["tail_descriptive"] == "True"),
                          "families": int(r["families"])})
        gains = []
        for c in CONTRAST if extended else tuple(CONTRAST)[:6]:
            params = {"variant": dataset, "replay": "common", "contrast": c, "k": k}
            m = one(self.contrasts, metric="mae", **params)
            # summarize.py exports only the macro endpoint for these contrasts.
            macro_only = {"none_minus_random", "median_minus_transfer_tail", "pooled_minus_tail_lowrank",
                          "pooled_minus_tail_rankone"}
            t = None if c in macro_only else one(self.contrasts, metric="tail_mae", **params)
            if t is not None and m["families"] != t["families"]:
                raise ValueError(f"support differs by metric for {c}")
            gains.append({"label": CONTRAST[c], "macro": effect(m), "tail": None if t is None else effect(t),
                          "families": int(m["families"]),
                          # The random-to-tail macro upper bound straddles +1 after two-decimal rounding.
                          "digits": 3 if c in {"none_minus_random", "random_minus_tail"} else 2})
        name = "oll-controlled" if dataset == "oll" else "mteb-baselines" if extended else "t1-controlled"
        self.tex(name, f"analysis/results/curves.csv, contrasts.csv: {dataset} blocked common k={k} (zero-query k=0)",
                 controlled({"policies": polys, "contrasts": gains}))

    def f2(self):
        cols = ("forecast", "realized", "alignment", "cost")
        steps = []
        rows = []
        for r in select(self.gain, variant="mteb", replay="common", regime="blocked"):
            step = {key: stats(r, key, f"{key}_lo", f"{key}_hi") for key in cols}
            k = int(r["k"])
            steps.append({"k": k, **step})
            diff = stats(r, "realized_minus_forecast", "realized_minus_forecast_lo", "realized_minus_forecast_hi")
            rows.append([str(k), *(num(step[key]["estimate"], 2) for key in cols), estimate(diff, 2, signed=True),
                         r["families"], r["unique_rows"], r["target_cell_episodes"]])
        source = "analysis/results/gain.csv: MTEB primary lineage-blocked common pooled path, unclipped"
        self.pdf("f2-gain", "gain", source, cohort_label="MTEB embeddings  |  Lineage-blocked replay", steps=steps)
        self.tex("f2-support", source, fragment("r" * 9,
                 ["Step", "Forecast", "Realized", "Alignment", "Cost", r"\shortstack[r]{Realized minus\\forecast}",
                  "Families", "Models", r"\shortstack[r]{Target\\episodes}"], [(None, rows)]))

    def cohorts_table(self):
        m, o = (one(self.cohorts, variant=d) for d in ("mteb", "oll"))
        reasons = {"baseline_or_cross_encoder": "Baseline or cross encoder", "no_lineage_evidence": "No lineage evidence",
                   "fewer_than_8_outcomes": "Fewer than eight retained outcomes", "other_revision_or_alias": "Other revision or alias",
                   "flagged": "Flagged", "merged": "Merged", "not_original": "Non-original weights",
                   "not_16bit": "Not 16-bit", "no_usable_checkpoint": "No usable checkpoint", "no_usable_base": "No usable base",
                   "keep": "Retained"}
        ma, oa = (r["eligible_row_audit_counts"] for r in (m, o))
        summary = [
            ["Unique evaluated rows", str(m["rows"]), str(o["rows"])],
            ["Retained tasks", str(m["tasks"]), str(o["tasks"])],
            ["Recorded outcome cells", str(m["cells"]), str(o["cells"])],
            [r"Observed fraction (\%)", num(100 * m["density"], 1), num(100 * o["density"], 1)],
            ["Complete rows", str(m["complete_rows"]), str(o["complete_rows"])],
            ["Constructed families", str(m["families"]), str(o["families"])],
            ["Documented / name-proxy rows", *(f"{r['documented_rows']} / {r['proxy_rows']}" for r in (m, o))],
            ["Median / largest family size", *(f"{r['median_family']:g} / {r['max_family']}" for r in (m, o))],
        ]
        self.tex("cohorts", "analysis/results/cohort.json: primary cohorts after attrition",
                 fragment("lrr", ["Retained cohort", "MTEB", "OLL v2"], [(None, summary)]))
        upstream = m["upstream"]
        ms = [["Upstream model directories", str(upstream["model_directories"])],
              ["Candidate roster tasks", str(upstream["v2_tasks"])],
              ["Compatible cells before cohort screen", str(upstream["compatible_cells"])],
              ["Candidate model revisions", str(sum(ma.values()))],
              *[[reasons[k], str(v)] for k, v in ma.items() if k != "keep"],
              ["Retained model revisions", str(ma["keep"])]]
        os = [["Exported submissions", str(sum(oa.values()))],
              *[[reasons[k], str(v)] for k, v in oa.items() if k != "keep"],
              ["Retained submissions", str(oa["keep"])]]
        self.tex("cohort-flow", "analysis/results/cohort.json: upstream counts and mutually exclusive row audit reasons",
                 fragment("lr", ["Stage or first exclusion reason", "Count"], [("MTEB embeddings", ms), ("OLL v2", os)]))

    def h1_audit(self):
        rows = []
        variants = (("mteb", "Primary MTEB", "common"), ("mteb", "Sibling-present subset", "documented_siblings"),
                    ("mteb_broader", "Broader blocking", "common"), ("mteb_documented", "Documented only", "common"),
                    ("mteb_version118", "Exact evaluator 1.18.0", "common"), ("oll", "Primary OLL v2", "common"),
                    ("oll_broader", "Broader blocking", "common"), ("oll_documented", "Documented only", "common"))
        for variant, label, replay in variants:
            params = {"variant": variant, "replay": replay, "metric": "mae"}
            a, b, c = (one(self.contrasts, contrast=which, **params) for which in
                       ("h1_row_gain", "h1_blocked_gain", "h1_interaction"))
            rows.append([text(label), *(estimate(effect(r), 2) for r in (a, b, c)), c["families"]])
        self.tex("h1-sensitivity", "analysis/results/contrasts.csv: H1 primary and challenge variants",
                 fragment("lrrrr", ["Cohort / replay", "Row gain", "Blocked gain", "Interaction", "Families"],
                          [("MTEB, four attempts", rows[:5]), ("OLL v2, two attempts", rows[5:])]))
        for d in LOCK_K:
            ck = []
            for variant, label, replay in variants:
                if not variant.startswith(d) or replay == "documented_siblings":
                    continue
                for reg in ("row", "blocked"):
                    fs = select(self.folds, variant=variant, regime=reg)
                    if not fs:
                        raise ValueError(f"missing fold audit: {variant}, {reg}")
                    by_seed = {}
                    for r in fs:
                        by_seed[r["seed"]] = by_seed.get(r["seed"], 0) + int(r["doc_sibling_rows"])
                    n_train = {r["n_train"] for r in fs}
                    if len(n_train) != 1:
                        raise ValueError(f"unmatched train sizes: {variant}")
                    pair = [int(r["pair_support_min"]) for r in fs]
                    ck.append([text(label), "Row" if reg == "row" else "Blocked", next(iter(n_train)),
                               " / ".join(str(by_seed[s]) for s in sorted(by_seed)), f"{min(pair)}--{max(pair)}"])
            self.tex(f"{d}-fold-audit", "analysis/results/folds.csv: sums of documented-sibling test rows by seed, min/max fold pair minima",
                     fragment("llrrr", ["Cohort", "Fit", "Train rows", "Sibling rows by seed", "Min pair range"], [(None, ck)]))

    def inner_audit(self):
        rows = []
        for d in LOCK_K:
            for scheme in ("row", "blocked"):
                fs = select(self.inner, variant=d, inner_scheme=scheme)
                history = [int(r["history_rows"]) for r in fs]
                totals = [sum(int(r[key]) for r in fs) for key in ("validation_rows", "component_sibling_rows",
                                                                 "documented_sibling_rows")]
                rows.append([LABEL[d], "Row" if scheme == "row" else "Family", f"{min(history)}--{max(history)}",
                             *(str(i) for i in totals)])
        headers = ["Cohort", "Historical CV", r"\shortstack[r]{Train rows\\per fit}",
                   r"\shortstack[r]{Validation\\row episodes}", r"\shortstack[r]{Component\\sibling}",
                   r"\shortstack[r]{Documented\\sibling}"]
        self.tex("inner-audit", "analysis/results/inner_folds.csv: history size ranges and validation sibling row-episode sums",
                 fragment("llrrrr", headers, [(None, rows)]))

    def dense(self):
        rows = []
        for method in ("pooled", "transfer_tail"):
            for replay, label in (("dense_uniform_half", "Uniform removal"), ("dense_type_half", "Type-aware removal")):
                r = one(self.contrasts, variant="mteb", replay=replay, metric="mae", contrast=f"{method}_half_minus_complete")
                rows.append([METHOD[method], label, estimate(effect(r), 2, signed=True), r["rows"], r["families"]])
        self.tex("dense-availability", "analysis/results/contrasts.csv: MTEB paired two-probe removal on dense cases",
                 fragment("llrrr", ["Panel", "Mask perturbation", "MAE increase", "Models", "Families"], [(None, rows)]))

    def availability_table(self):
        cohorts = ("mteb", "mteb_version118")
        common = dict(replay="common", regime="blocked", k=4)
        absolute, paired = [], []
        for key, label in (("variance_all", "Variance, all returns assumed"),
                           ("variance_mask", "Variance, historical return mask"), ("mask_row", "Empirical row replay")):
            vals = []
            for v in cohorts:
                r = one(self.availability, variant=v, method=key, **common)
                vals.extend([estimate(stats(r, "mae", "lo", "hi"), 2), num(f(r, "mean_returned"), 2)])
            absolute.append([label, *vals])
        for a, b, label in (("variance_all", "variance_mask", "Unmasked minus masked variance"),
                            ("variance_mask", "mask_row", "Masked variance minus empirical"),
                            ("variance_all", "mask_row", "Unmasked variance minus empirical")):
            vals = []
            for v in cohorts:
                r = one(self.avail_contrasts, variant=v, first=a, second=b, **common)
                vals.extend([estimate(effect(r), 2, signed=True), DASH])
            paired.append([label, *vals])
        self.tex("availability-diagnostic", "analysis/results/availability_diagnostic.csv, availability_contrasts.csv; post-lock MTEB",
                 fragment("lrrrr", ["Historical selection rule", "Primary MAE", "Returns", "v1.18.0 MAE", "Returns"],
                          [("Absolute error and mean probe returns", absolute), ("Paired MAE gains (first minus second)", paired)]))

    def synthetic_table(self):
        rows = [[text(r["environment"].capitalize()), text({"complete": "Complete", "uniform50": "Uniform half",
                  "innovation_dependent50": "Innovation-dependent half"}[r["availability"]]),
                 f"{int(r['counts'])} / {int(r['total'])}", num(r["forecast_sq_pts"], 2),
                 num(r["realized_sq_pts"], 2), num(r["intent_to_query_gain_sq_pts"], 2)] for r in self.synthetic]
        self.tex("gain-simulation", "analysis/results/synthetic.json: explicit bounded stationary / sign-reversal controls",
                 fragment("llrrrr", ["Environment", "Availability", "Returned / total", "Forecast", "Realized", "Intent-to-query"],
                          [(None, rows)]))

    def run(self):
        for dataset in LOCK_K:
            self.f1(dataset)
            self.common_curves(dataset)
            self.f3(dataset)
            self.t1(dataset, extended=dataset == "oll")
        self.t1("mteb", extended=True)
        self.operational_comparators()
        self.diversity_controls()
        self.f2()
        self.cohorts_table()
        self.h1_audit()
        self.inner_audit()
        self.dense()
        self.availability_table()
        self.synthetic_table()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analysis/results"))
    parser.add_argument("--output", type=Path, default=Path("figures/generated"))
    args = parser.parse_args()
    Build(args.results, args.output).run()


if __name__ == "__main__":
    main()
