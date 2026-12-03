"""Reproduces the numbers that the text of the paper quotes from results/tables (run from the repository root: python3 -I notes/paper_numbers.py).
Every figure in sections/results.tex, abstract.tex and the appendix sweeps is printed here with the table it comes from."""
import pandas as pd, numpy as np
T = "results/tables/"
rd = lambda n: pd.read_parquet(T + n + ".parquet")
ct, cs, nb, vs, vc = rd("cell_tests"), rd("cell_summary"), rd("noise_bias"), rd("variance_sources"), rd("variance_components")
print("== default A_K, d>=12 (cell_tests)")
a = ct[(ct.arm == "A_K") & ct.is_default_budget & (ct.d >= 12)]
for c in ("top1", "top3"):
    x = a[a.conclusion == c]
    print(c, x.test.value_counts().to_dict(), "pass share", x.pass_share.min(), x.pass_share.max(), "lower", x.ci_lo.min().round(3), x.ci_lo.max().round(3),
          "tied", x.tied_share.min().round(3), x.tied_share.max().round(3), "n_non_tied", x.n_non_tied.min(), x.n_non_tied.max(), "all-instance", x.all_share.min().round(3), x.all_share.max().round(3))
x = a[(a.conclusion == "top3") & (a.test == "inconclusive")]; print(x[["dataset", "model", "n_non_tied"]].to_string())
d = ct[(ct.arm == "D") & (ct.budget_label.str.startswith("500"))]
for c in ("top1", "top3"):
    x = d[d.conclusion == c]; print("A_P stand-in", c, x.test.value_counts().to_dict(), x.ci_lo.min().round(3), x.ci_lo.max().round(3))
print("== all-instance test of the default (cell_summary, stratum all)")
c = cs[(cs.arm == "A_K") & cs.is_default_budget & (cs.d >= 12) & (cs.stratum == "all") & (((cs.measure == "top1_agree") & (cs.k == 1) & (cs.threshold == .95)) | ((cs.measure == "jaccard_k") & (cs.k == 3) & (cs.threshold == .8)))]
c = c.assign(t=np.where(c.ci_lo >= .9, "pass", np.where(c.ci_hi < .9, "fail", "inconclusive")))
print(c[["dataset", "model", "k", "pass_share", "ci_lo", "ci_hi", "t"]].round(3).to_string())
print("== noise = bias, A_K default"); print(nb[(nb.arm == "A_K") & (nb.d >= 12)][["dataset", "model", "noise", "bias"]].to_string()); print("bias>=noise everywhere:", bool((nb.bias >= nb.noise - 1e-9).all()))
print("== sweeps (A_K default, d>=12): tau and threshold")
def tst(r): return "pass" if r.ci_lo >= .9 else ("fail" if r.ci_hi < .9 else "inconclusive")
s = cs[(cs.arm == "A_K") & cs.is_default_budget & (cs.d >= 12) & (cs.stratum != "all") & (((cs.measure == "top1_agree") & (cs.k == 1)) | ((cs.measure == "jaccard_k") & (cs.k == 3)))]
s = s.assign(t=s.apply(tst, axis=1), nt=s.n_stratum / s.n_instances)
print(s.groupby(["measure", "stratum", "threshold"]).t.value_counts().unstack(fill_value=0).to_string())
print(s.groupby(["measure", "stratum"]).nt.agg(["min", "max"]).round(2).to_string())
print("== minimum sufficient budgets, B and D (cell_tests, budgets <= default; stays passing)")
def minsuf(g):
    g = g[g.budget_label != "4x default"]; g = g[g.budget_label != "500 (A_P stand-in)"].sort_values("n_coalitions"); ok = (g.test == "pass").values; b = None
    for i in range(len(g) - 1, -1, -1):
        if ok[i]: b = i
        else: break
    return None if b is None else g.iloc[b].budget_label
r = []
for (ds, m, arm, c), g in ct[ct.arm.isin(["B", "D"]) & ct.conclusion.isin(["top1", "top3"])].groupby(["dataset", "model", "arm", "conclusion"]):
    r.append(dict(dataset=ds, d=g.d.iloc[0], model=m, arm=arm, conclusion=c, ms=minsuf(g)))
r = pd.DataFrame(r); r["ms"] = r.ms.fillna("none")
print(r.groupby(["arm", "conclusion", r.d >= 12]).ms.value_counts().unstack(fill_value=0).to_string())
print("== E3 at the deployment budget"); dm = {"german": 2088, "acspubcov": 2084, "pima": 128, "gmsc": 160, "acsincome": 160}
v = vs[vs.apply(lambda r: r.budget == dm[r.dataset], axis=1)]; p = v.pivot_table(index=["dataset", "model"], columns="source", values="top1")
nl = p[p.index.get_level_values(1) != "LR"]; print(nl[["explainer", "retrain", "background"]].agg(["min", "max"]).round(3).to_string()); print("LR background", p.xs("LR", level=1).background.round(3).tolist())
x = vc[vc.apply(lambda r: r.budget == dm[r.dataset], axis=1) & (vc.measure == "top1")]
for ratio in ("explainer_over_retrain", "explainer_over_background"):
    y = x[x.ratio == ratio]; print(ratio, len(y), y.value.min().round(3), y.value.max().round(3), "median", y.value.median().round(3))
print("== near-tie fragility (tied_retrain)")
t = rd("tied_retrain"); t = t[t.model != "LR"]
for k in (1, 3):
    c1, c2 = f"exact_top{k}_flips_retrain", f"exact_top{k}_flips_background"; g = t[t.k == k]
    print(k, g.groupby("tied_t005")[[c1, c2]].mean().round(3).to_dict(), g.groupby("tied_t005").size().to_dict(), "cells", g.groupby(["dataset", "model"]).ngroups)
print("== doubling effect"); de = rd("doubling_effect"); print(de.groupby(["arm", "k", "measure", "stratum"]).effect.agg(["median", "min", "max"]).round(3).to_string())
print("== singular share at 2d"); sr = rd("singular_runs"); print(sr[sr.singular_share > .1].singular_share.agg(["min", "max"]).round(3).to_dict())
print("== E4 AUROC pooled budgets"); ds = rd("diagnostics_summary"); p = ds[(ds.level == "pooled_budgets") & (ds.metric == "auroc")]
print(p.groupby(["conclusion", "diagnostic"]).value.agg(["min", "max"]).round(3).to_string())
print(p[(p.diagnostic == "logistic") & (p.split == "held-out dataset test")].groupby("conclusion").value.agg(["min", "max"]).round(3).to_string())
ac = rd("adaptive_curve"); a = ac[ac.policy == "adaptive"].assign(g=lambda d: d.reproducibility - d.fixed_same_cost).dropna(subset=["g"])
print("adaptive gain", a.g.mean().round(4), a.g.min().round(3), a.g.max().round(3), len(a), (a.g > 0).mean().round(2), a.n_instances.unique())
print("== E1"); l = rd("linear_validation").dropna(subset=["top1_pred"])
for m in ("top1", "jac3"): e = (l[m + "_sim"] - l[m + "_pred"]).abs(); print(m, e.mean().round(3), e.max().round(3))
print("== cross-explainer A_P vs D500, top-1"); x = rd("cross_explainer"); x = x[(x.pair == "A_P_vs_D500") & (x.measure == "top1")]
print(((x.cross - x[["within_first", "within_second"]].min(axis=1)).abs()).max().round(3), (x.cross - x[["within_first", "within_second"]].max(axis=1)).abs().max().round(3))
_a = rd("adaptive_curve").dropna(subset=["gain"])
print("adaptive gain CI: share with lower end > 0", round((_a.gain_lo > 0).mean(), 2), "upper end < 0", round((_a.gain_hi < 0).mean(), 2))

print("== tied stratum, A_K default, d>=12 (tied_stratum)")
_t = pd.read_parquet("results/tables/tied_stratum.parquet")
_t = _t[(_t.arm == "A_K") & (_t.d >= 12) & _t.is_default_budget]
print(_t.groupby(["conclusion", "stratum"]).pass_share.agg(["min", "max", "size"]).round(3))
