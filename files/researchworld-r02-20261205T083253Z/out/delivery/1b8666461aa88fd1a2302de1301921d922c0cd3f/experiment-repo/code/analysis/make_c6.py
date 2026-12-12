"""C6 decision map: for each measured regime (a synthetic size cell, or a real-data run) which conformal region to use under the Outline's rule.
Rule: a method *qualifies* if the null-corrected worst-slice gap of every slice scheme of the regime has its 95% interval's upper end <= MARGIN (0.02), schemes S1, S2, S2d (+ S3 where D <= 10);
for a Mondrian method on its own groups the gap is taken against the exactly valid Mondrian reference (`net_vs_valid_ref`), because the permutation null does not contain the group-threshold noise.
Among qualifiers, choose the smallest paired log-volume ratio to split-L2 under a named measure M (Lebesgue, Fisher-Rao, Aitchison); methods whose ratio interval overlaps the best one's are listed as `indistinguishable`.
If no method qualifies, the entry says so and gives the method with the smallest worst-slice gap (labelled). Only regimes with a measured size cell are stated.
Output: results/claims/C6_decision_map.csv, results/claims/C6_margin_outcomes.csv (per regime x method x scheme: null used, net gap with interval, outcome against the margin)"""
import numpy as np, pandas as pd
MARGIN = 0.02
MIN_KEPT = 0.5   # a size ratio is reported as not estimable (n.e.) when fewer than this share of (replicate, test point) pairs passed the ESS >= 100 filter for the chosen method
METHODS = ["split-L2", "split-TV", "split-Hel", "split-KL", "split-Ait", "split-LNL2", "mond-S1-L2", "mond-S2-L2", "HPD-Dir", "ellipsoid"]   # marginally valid methods
MEAS = {"Lebesgue": "leb", "Fisher-Rao": "fr", "Aitchison": "ait"}
def decide(gap, size, regime, schemes):
    """gap: rows method x scheme with net_eff, net_hi_eff; size: rows method with dlv_*, dlv_*_lo/hi."""
    q = []
    for m in METHODS:
        g = gap[(gap.method == m) & gap.scheme.isin(schemes)]
        if len(g) == len(schemes) and (g.net_hi_eff <= MARGIN).all(): q.append(m)
    worst = gap[gap.method.isin(METHODS) & gap.scheme.isin(schemes)].groupby("method").net_hi_eff.max().sort_values()
    out = []
    for M, k in MEAS.items():
        r = dict(regime, measure=M, qualifying=";".join(q), n_qualifying=len(q))
        if q:
            sz = size[size.method.isin(q)].set_index("method"); best = sz[f"dlv_{k}"].idxmin(); b = sz.loc[best]
            r.update(choice=best, choice_dlv=b[f"dlv_{k}"], choice_dlv_lo=b[f"dlv_{k}_lo"], choice_dlv_hi=b[f"dlv_{k}_hi"],
                     indistinguishable=";".join(sz.index[(sz[f"dlv_{k}_hi"] >= b[f"dlv_{k}_lo"]) & (sz[f"dlv_{k}_lo"] <= b[f"dlv_{k}_hi"])]))
            r["choice_frac_kept"] = b[f"frac_kept_{k}"]
            if b[f"frac_kept_{k}"] < MIN_KEPT:   # the size ratio rests on fewer than half of the paired points: not estimable (Aitchison measure at D=20)
                r.update(choice_if_computed=best, choice="n.e. (size not estimable: share of paired points kept < 0.5)", indistinguishable="")
        else:
            r.update(choice="none qualifies", fallback_smallest_worst_gap=worst.index[0] if len(worst) else "", fallback_upper_gap=worst.iloc[0] if len(worst) else np.nan)
        out.append(r)
    return out
def own_ref(g):
    g = g.copy(); g["net_eff"] = g.net_mean; g["net_hi_eff"] = g.net_hi; g["net_lo_eff"] = g.net_lo; g["null_used"] = "permutation of slice labels over test points"
    m = g.get("net_vs_valid_ref")
    if m is not None:
        ok = m.notna(); half = g.net_hi - g.net_mean; g.loc[ok, "net_eff"] = m[ok]; g.loc[ok, "net_hi_eff"] = m[ok] + half[ok]; g.loc[ok, "net_lo_eff"] = m[ok] - half[ok]
        g.loc[ok, "null_used"] = "guarantee law of a per-group-calibrated (Mondrian) method on its own groups"
    return g
rows = []
G = pd.read_csv("results/claims/C1_worst_slice_gap.csv"); S = pd.read_csv("results/claims/C2_size.csv"); S = S[S.stratum == "all"]
for cell in sorted(S.cell.unique()):
    g = own_ref(G[G.cell == cell]); c = g.iloc[0]; schemes = ["S1", "S2", "S2d"] + (["S3"] if c.D <= 10 else [])
    reg = dict(regime=cell, source="synthetic cell results/synth/" + cell + " + results/size/" + cell, D=c.D, kappa=c.kappa, s=c.s, mis=c.mis, law=c.law, n_cal=c.n_cal, alpha=c.alpha,
               boundary_mass_min_mu_lt_0p02=c.pop_frac_min_mu_lt_0p02, schemes=",".join(schemes))
    for r in decide(g, S[S.cell == cell], reg, schemes):
        r["do_not_extrapolate"] = (f"measured only at D={int(c.D)}, kappa={c.kappa:g}, s={c.s:g}, mis={c.mis:g}, n_cal={int(c.n_cal)}, alpha={c.alpha:g}, {c.law} law, predictor {c.predictor}, "
                                   f"{int(c.replicates)} replicates (size: first 40 x 60 test points), clr zero-replacement eps={c.eps:g}; the choice under Aitchison depends on eps")
        rows.append(r)
# real-data regimes: gap rows of C4 (200 random splits; net_hi = upper end of the item-bootstrap interval of the null-corrected worst-slice gap), sizes of results/size_real (20 splits x 100 items)
GR = pd.read_csv("results/claims/C4_real_worst_slice_gap.csv"); SR = pd.read_csv("results/claims/C2_size_real.csv"); SR = SR[SR.stratum == "all"]
REAL = {"cifar10h_ep16": "cifar10h:16", "mnli_deberta": "chaos_mnli:deberta_v3_nli", "mnli_roberta": "chaos_mnli:roberta_large_mnli", "snli_deberta": "chaos_snli:deberta_v3_nli", "snli_roberta": "chaos_snli:roberta_large_mnli"}
for cell, ds in REAL.items():
    g = GR[GR.dataset == ds].copy(); g["net_eff"] = g.net; g["net_hi_eff"] = g.net_hi; c = g.iloc[0]; schemes = ["S1", "S2", "S2d", "S3"]
    D = 10 if cell.startswith("cifar") else 3
    reg = dict(regime=cell, source=f"real data results/real/{cell} + results/size_real/{cell}", D=D, kappa=np.nan, s=np.nan, mis=np.nan, law="real labels", n_cal=c.n_cal, alpha=c.alpha, boundary_mass_min_mu_lt_0p02=np.nan, schemes=",".join(schemes))
    for r in decide(g, SR[SR.cell == cell], reg, schemes):
        r["do_not_extrapolate"] = (f"measured only on {ds} with n_fit={int(c.n_fit)}, n_cal={int(c.n_cal)}, alpha={c.alpha:g}, {int(c.splits)} random splits; Mondrian methods are judged against the permutation null (no exactly-valid reference on real data), "
                                   f"sizes from 20 splits x 100 items (`frac_kept_*` in C2_size_real.csv); clr zero-replacement eps={c.eps:g}")
        rows.append(r)
pd.DataFrame(rows).to_csv("results/claims/C6_decision_map.csv", index=False)
# margin outcome per regime x method x scheme (story-repo#7): the rule's input, not only the trend in kappa. Every synthetic cell that has a gap run (not only those with a size cell) and every real run.
def outcome(lo, hi): return "below margin (upper end <= 0.02)" if hi <= MARGIN else ("above margin (lower end > 0.02)" if lo > MARGIN else "inconclusive")
mo = []
for cell in sorted(G.cell.unique()):
    g = own_ref(G[G.cell == cell]); g = g[g.method.isin(METHODS + ["split-L2+fit"])]; c = g.iloc[0]
    for _, r in g.iterrows():
        mo.append(dict(regime=cell, data="synthetic", D=c.D, kappa=c.kappa, s=c.s, mis=c.mis, n_cal=c.n_cal, alpha=c.alpha, method=r.method, scheme=r.scheme, in_rule=(r.scheme in ["S1", "S2", "S2d"] or (r.scheme == "S3" and c.D <= 10)),
                       null_used=r.null_used, net=r.net_eff, net_lo=r.net_lo_eff, net_hi=r.net_hi_eff, outcome=outcome(r.net_lo_eff, r.net_hi_eff)))
for cell, ds in REAL.items():
    g = GR[GR.dataset == ds]; g = g[g.method.isin(METHODS + ["split-L2+fit"])]
    for _, r in g.iterrows():
        mo.append(dict(regime=cell, data="real", D=10 if cell.startswith("cifar") else 3, n_cal=r.n_cal, alpha=r.alpha, method=r.method, scheme=r.scheme, in_rule=True,
                       null_used="permutation of slice labels over items (item bootstrap interval; coverage indicators are averaged over the random splits, which averages out calibration noise)",
                       net=r.net, net_lo=r.net_lo, net_hi=r.net_hi, outcome=outcome(r.net_lo, r.net_hi)))
mo = pd.DataFrame(mo)
q = mo[mo.in_rule].groupby(["regime", "method"]).apply(lambda g: bool((g.net_hi <= MARGIN).all()), include_groups=False).rename("method_qualifies")
mo = mo.merge(q.reset_index(), on=["regime", "method"], how="left"); mo.to_csv("results/claims/C6_margin_outcomes.csv", index=False)
print(pd.DataFrame(rows)[["regime", "measure", "n_qualifying", "choice", "choice_dlv", "indistinguishable"]].to_string())
