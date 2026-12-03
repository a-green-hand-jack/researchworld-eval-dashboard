"""Headline views of the claim tables (subsets, no new computation): results/tables/h1_kernel_default_budget.csv (kernel/baselines at the library-default budget 2d+2048) and h2_dcurve.csv (kernel vs kernel_default by d). Usage: python src/headline.py"""
import os
import pandas as pd
T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
c = pd.read_csv(f"{T}/c1_c3_cell.csv")
c["dfl"] = 2 * c.d + 2048
h1 = c[(c.budget == c.dfl) & (c.ref_method != "unbiased_ref")]
h1 = h1[["dataset", "model", "d", "explainer", "k", "budget", "n_cluster", "ref_method", "mean_r", "r_lo", "r_hi",
         "p10_r", "frac_r_lt_90", "mean_r_eps", "agree", "sign_ok"]].sort_values(["dataset", "model", "explainer", "k"])
# review of v1 (item 5): mark cells the default-budget headline should not average over. additive_exact: LR on the logit (closed-form reference, every estimator
# sees an additive game); rho_median: median per-instance non-additivity of the explained output (src/nonadditivity.py, 0 = additive); trivial: kernel r_3 = 1 for every
# instance (all runs) already at the smallest budget run in the cell (the cell cannot show any failure)
im = pd.read_csv(f"{T}/instance_metrics.csv", usecols=["dataset", "model", "mseed", "explainer", "budget", "inst", "k", "r_k", "ref_method"])
im = im[(im.ref_method != "unbiased_ref") & (im.explainer == "kernel") & (im.k == 3)]
sm = im[im.budget == im.groupby(["dataset", "model"]).budget.transform("min")].groupby(["dataset", "model"]).agg(smallest_budget=("budget", "first"), n_inst_smallest=("r_k", "size"), frac_inst_r3_eq1_smallest=("r_k", lambda x: float((x >= 1).mean()))).reset_index()
import glob
na = pd.concat([pd.read_csv(f) for f in glob.glob(f"{T}/nonadditivity_*.csv")]).groupby(["dataset", "model"]).rho.median().rename("rho_median").reset_index()
h1 = h1.merge(sm, on=["dataset", "model"], how="left").merge(na, on=["dataset", "model"], how="left")
h1["additive_exact"] = h1.model.str.endswith("lr_logit")
h1["smallest_is_default"] = h1.smallest_budget == 2 * h1.d + 2048     # d-curve cells were run at the default and 4x only: "trivial" there means saturated at the default, not shown to be easy at smaller budgets
h1["trivial"] = h1.frac_inst_r3_eq1_smallest >= 1
h1["headline_cell"] = ~h1.additive_exact & ~h1.trivial
h1.to_csv(f"{T}/h1_kernel_default_budget.csv", index=False)
hk = h1[(h1.explainer == "kernel") & (h1.k == 3)].drop_duplicates(["dataset", "model"])
rng = []
for lab, g in (("all kernel cells", hk), ("non-additive, non-trivial", hk[hk.headline_cell]), ("additive_exact (LR on the logit)", hk[hk.additive_exact]), ("trivial", hk[hk.trivial]), ("non-additive, non-trivial, grid reaches below the default", hk[hk.headline_cell & ~hk.smallest_is_default])):
    rng.append(dict(set=lab, n_cells=len(g), r3_min=g.mean_r.min(), r3_median=g.mean_r.median(), r3_max=g.mean_r.max(), cells=";".join(g.dataset + ":" + g.model)))
pd.DataFrame(rng).to_csv(f"{T}/h1_headline_range.csv", index=False)
print(pd.DataFrame(rng).round(3).to_string())
d = pd.read_csv(f"{T}/c5_default.csv")
d = d[d.default_budget].sort_values(["model", "d", "k"])
d.to_csv(f"{T}/h2_dcurve.csv", index=False)
print(len(h1), len(d))
