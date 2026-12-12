"""Every derived number quoted in the paper text that is not a column of a results file: recomputed from results/*.
Output results/paper_numbers.csv (long format): quantity, dataset, model, explainer, budget, other, value, n, definition.
Conventions: 'median over models' = median of the four per-model cell values (per-model cell = results/cells_*.csv row);
'pooled' = over all (model seed, instance) units of all models.  The E1 cells (380 before German was added, 540 with it) = Pima, ACS-Income, ACS-Employment, German and Arrhythmia XGB
(Arrhythmia LR, the additive limiting case, is excluded from counts of verdicts).  Run: python3 code/scripts/paper_numbers.py [--cache DIR] [--results DIR]"""
import argparse, glob, json, os
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--results", default="results")
ap.add_argument("--cache", default="/hutian/work/cache")
a = ap.parse_args()
R = a.results
SMALL = ["pima", "acs_income", "acs_employment", "german"]  # datasets with an exact enumeration reference
rows = []


def add(q, value, definition, n=None, dataset="", model="", explainer="", budget="", other=""):
    rows.append(dict(quantity=q, dataset=dataset, model=model, explainer=explainer, budget=budget, other=other, value=value, n=n, definition=definition))


C = pd.concat([pd.read_csv(f"{R}/cells_{s}.csv") for s in SMALL + ["arrhythmia"]], ignore_index=True)
CE1 = C[~((C.dataset == "arrhythmia") & (C.model == "lr"))]
I = pd.concat([pd.read_parquet(f"{R}/instance_level_{s}.parquet") for s in SMALL], ignore_index=True)

# --- verdict counts, tie exclusions, certainty of verdicts, which criterion binds
for (e, v), n in CE1.groupby(["explainer", "verdict"]).size().items():
    add("n_cells_by_verdict", int(n), "number of (dataset, model, budget) cells of the E1 cells (Arrhythmia LR excluded) with this verdict", n=int((CE1.explainer == e).sum()), explainer=e, other=v)
add("n_cells", len(CE1), "cells in cells_*.csv, Arrhythmia LR excluded")
add("n_tied_instances", int(C.n_tied.sum()), "instances excluded as tied (3rd/4th |phi| within 1e-6 relative) over all cells")
add("share_verdict_ci_certain", float(CE1.verdict_ci_certain.mean()), "share of the E1 cells whose verdict is the same at both ends of the 95% bootstrap interval of the pass fraction", n=len(CE1))
ns = CE1[CE1.verdict != "sufficient"]
add("share_rank_binding", float((ns.frac_rank <= ns.frac_mag).mean()), "among not-sufficient cells, share with frac_rank <= frac_mag", n=len(ns))
for (ds, mdl, e), g in CE1[CE1.verdict == "sufficient"].groupby(["dataset", "model", "explainer"]):
    add("smallest_sufficient_budget", float(g.budget.min()), "smallest budget with verdict sufficient (absent = not reached)", dataset=ds, model=mdl, explainer=e)

# --- sufficient cells per explainer under each sensitivity variant (from sensitivity_cells.csv)
SC = pd.read_csv(f"{R}/sensitivity_cells.csv")
for (v, e), g in SC.groupby(["variant", "explainer"]):
    add("n_sufficient_cells_by_variant", int((g.verdict == "sufficient").sum()), "number of (dataset, model, budget) cells with verdict sufficient under this threshold variant (other = variant), sensitivity_cells.csv; zero counts included", n=len(g), explainer=e, other=v)

# --- kernel by dataset and budget (E1 small datasets)
for (ds, m), g in C[(C.explainer == "kernel") & C.dataset.isin(SMALL)].groupby(["dataset", "budget"]):
    for col in ("median_rel_l2", "frac_rank", "frac_mag", "frac_pass"):
        add(f"kernel_{col}_median_over_models", float(g[col].median()), f"median over the four models of the cell value {col}", n=len(g), dataset=ds, explainer="kernel", budget=m)
for (ds, m), g in I[I.explainer == "kernel"].groupby(["dataset", "budget"]):
    add("kernel_median_rel_l2_pooled", float(g.rel_l2_med.median()), "median over pooled (model, seed, instance) of the per-instance median relative L2", n=len(g), dataset=ds, explainer="kernel", budget=m)
    add("kernel_frac_mag_pooled", float(g.magnitude_reliable[~g.tie_excluded].mean()), "pooled share of instances meeting the magnitude criterion", n=int((~g.tie_excluded).sum()), dataset=ds, explainer="kernel", budget=m)
    add("kernel_frac_rank_pooled", float(g.rank_reliable[~g.tie_excluded].mean()), "pooled share of instances meeting the rank criterion", n=int((~g.tie_excluded).sum()), dataset=ds, explainer="kernel", budget=m)
for (ds, mdl), g in C[(C.explainer == "kernel") & (C.budget == 2000) & (C.dataset == "acs_employment")].groupby(["dataset", "model"]):
    add("kernel_frac_pass_m2000", float(g.frac_pass.iloc[0]), "ACS-Employment kernel m=2000 pass fraction", dataset=ds, model=mdl, explainer="kernel", budget=2000)

# --- estimator error ratios at m=200 (median over models of the cell median relative L2)
for ds in SMALL:
    g = C[(C.dataset == ds) & (C.budget == 200)].groupby("explainer").median_rel_l2.median()
    for e, v in g.items():
        add("median_rel_l2_m200_median_over_models", float(v), "median over the four models of the cell median relative L2 at m=200", dataset=ds, explainer=e, budget=200)
        add("rel_l2_ratio_to_kernel_m200", float(v / g["kernel"]), "median relative L2 of the estimator / that of kernel at m=200 (both median over models)", dataset=ds, explainer=e, budget=200)

# --- noise-normalised gap: P(top-3 wrong | z), z = gap3 / sd_rel, non-tied rows of the enumeration datasets (Pima, ACS-Income, ACS-Employment, German)
J = I[~I.tie_excluded].copy()
J["z"] = J.gap3 / J.sd_rel
J["wrong"] = 1 - J.p_top3_exact
J["zbin"] = pd.cut(J.z, [0, 0.25, 0.5, 1, 2, np.inf])
for (e, zb), g in J.groupby(["explainer", "zbin"], observed=True):
    add("p_top3_wrong_given_z", float(g.wrong.mean()), "mean over rows (instance x model x budget) of 1 - P_run[top-3 == exact] in the bin of z = gap3/sd_rel; gap3 = (|phi|_(3)-|phi|_(4))/||phi||, sd_rel = run-to-run sd of the attribution vector / ||mean attribution||, all R=30 runs", n=len(g), explainer=e, other=str(zb))

# --- E4
for ds in ("pima", "acs_income", "acs_employment", "german"):
    ec = pd.read_csv(f"{R}/e4_equalcost_{ds}.csv")
    for e, g in ec.groupby("explainer"):
        add("equalcost_diff_frac_pass_mean", float(g.diff_frac_pass.mean()), "mean over models and budgets m of (pass fraction of the mean of 3 runs at m) - (pass fraction of one run at 3m); mean of the three attribution vectors, then both criteria applied to it", n=len(g), dataset=ds, explainer=e)
        for m, h in g.groupby("budget_m"):
            add("equalcost_diff_frac_pass_by_budget", float(h.diff_frac_pass.mean()), "mean over models", n=len(h), dataset=ds, explainer=e, budget=m)
        # rows whose two arms cost within 10% (permutation stops at whole pairs: at small m the single run at 3m and the three runs at m can differ much in evaluations used)
        mt = g[(g.evals_single3m / g.evals_avg3).between(0.9, 1.1)]
        if len(mt):
            add("equalcost_diff_frac_pass_matched_mean", float(mt.diff_frac_pass.mean()), "as equalcost_diff_frac_pass_mean over the rows whose evaluations used by the single run at 3m are within 0.9-1.1 of those of the three runs at m (all rows for kernel and leverage)", n=len(mt), dataset=ds, explainer=e)
    fl = pd.read_csv(f"{R}/e4_flags_{ds}.csv")
    for (t, r), g in fl.groupby(["target", "r_runs"]):
        add("flag_auc_mean", float(g.auc.mean()), "mean over (model, explainer, budget) configurations of the AUC of 1 - mean pairwise top-3 Jaccard among r runs; disjoint groups of r of the 30 runs", n=len(g), dataset=ds, other=f"{t};r={r}")
        if t == "instance_not_rank_reliable":
            add("any_disagree_tpr_mean", float(g.tpr_any_disagree.mean()), "share of unreliable instances flagged by any disagreement among r runs", dataset=ds, other=f"r={r}")
            add("any_disagree_fpr_mean", float(g.fpr_any_disagree.mean()), "share of reliable instances flagged", dataset=ds, other=f"r={r}")
    ga = pd.read_csv(f"{R}/e4_gap_auc_{ds}.csv")
    for p, g in ga.groupby("predictor"):
        add("gap_auc_mean", float(g.auc.mean()), "AUC of -z for instance-level rank failure (P_run < 0.9); z_runs = mean_r D_r / sd_r D_r over ALL R=30 runs, z_exact = exact gap / sd_r D_r; mean over configurations", n=len(g), dataset=ds, other=p)
        add("gap_auc_min", float(g.auc.min()), "minimum over configurations", n=len(g), dataset=ds, other=p)

    fw = pd.read_csv(f"{R}/e4_gap_auc_fewruns_{ds}.csv")
    for r, g in fw.groupby("r_runs"):
        add("gap_auc_fewruns_mean", float(g.auc.mean()), "AUC of -z_runs computed from disjoint groups of r runs (scripts/z_fewruns.py), mean over configurations", n=len(g), dataset=ds, other=f"r={r}")
        add("gap_auc_fewruns_min", float(g.auc.min()), "minimum over configurations", n=len(g), dataset=ds, other=f"r={r}")

# --- noise sources (average over the models present)
ns_ = pd.read_csv(f"{R}/noise_sources.csv")
for (ds, src, det), g in ns_.groupby(["dataset", "source", "detail"]):
    add("noise_rel_spread_mean_over_models", float(g.rel_spread_mean.mean()), "unweighted mean over the models present (retrain_seed: rf, xgb, mlp only) of the per-model mean relative spread", n=len(g), dataset=ds, other=f"{src};{det}")
    add("noise_top3_agree_mean_over_models", float(g.top3_agree_mean.mean()), "unweighted mean over the models present of the per-model mean pairwise top-3 agreement", n=len(g), dataset=ds, other=f"{src};{det}")

# --- E0: ratios and counts from validation/*.json
rat, nin = [], []
for f in glob.glob(f"{R}/validation/validate_*_s0.json"):
    kind = "kernel" if "validate_kernel" in f else "perm"
    for rec in json.load(open(f)):
        for k, v in rec.items():
            if isinstance(v, dict) and "rel_err_own" in v:
                r = v["rel_err_own"] / v["rel_err_lib"]
                t = v["paired_diff_err"] / v["paired_diff_se"]
                rat.append((kind, rec["dataset"], rec["model"], k, r, t))
E0 = pd.DataFrame(rat, columns=["kind", "dataset", "model", "budget", "ratio", "t"])
for kind, g in E0.groupby("kind"):
    add("e0_ratio_own_to_lib_min", float(g.ratio.min()), "ratio of our mean relative error to the library's, minimum over cells", n=len(g), explainer=kind)
    add("e0_ratio_own_to_lib_max", float(g.ratio.max()), "maximum over cells", n=len(g), explainer=kind)
    add("e0_n_within_1.5se", int((g.t.abs() <= 1.5).sum()), "cells with |paired difference / SE| <= 1.5", n=len(g), explainer=kind)
add("e0_n_cells_within_5pct", int(((E0.ratio - 1).abs() <= 0.05).sum()), "cells (kernel + permutation) with ratio within 5%", n=len(E0))

# --- exact references: efficiency error of the enumeration (needs the value-function cache, which is not delivered)
effs = []
for f in sorted(glob.glob(f"{a.cache}/*.npz")):
    z = np.load(f)
    if "T" in z.files:
        T, phi = z["T"], z["phi"]
        effs.append((os.path.basename(f)[:-4], float(np.abs(phi.sum(1) - (T[:, -1] - T[:, 0])).max())))
if effs:
    for nm, v in effs:
        add("efficiency_error_max", v, "max over instances of |sum_j phi_j - (v(full) - v(empty))| of the enumerated Shapley value", other=nm)
    add("efficiency_error_max_all", max(v for _, v in effs), "maximum over all tabulated model configurations", n=len(effs))
pd.DataFrame(rows).to_csv(f"{R}/paper_numbers.csv", index=False, float_format="%.5g")
print(len(rows), "rows")
