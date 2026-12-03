"""Views of the E3 map and of the interval grids (request story-repo#7 item 3 and 4); no new runs.
(a) map by noise level sigma and under the alternative scale delta (= 1);
(b) per mechanism: median relative RMSE per estimator on synthetic cells, and the cells where Chin-linear (OLS_lin_f) is worse than Hajek75 or DM;
(c) the map under the stricter pre-run criterion `accurate_prereg` (RMSE <= 0.25 and |bias| <= 0.15);
(d) real-graph cells whose class differs from the matched synthetic cell (same mechanism, gamma, estimator, sigma = 1);
(e) coverage of the 95 % intervals by cell type (design x noise dependence), E8 and E1.
Class rule: PREREG 'Map classes' (common.map_class); 'class of the median' = the rule applied to the group median of relrmse and of sign_ok."""
from common import *
from scipy.stats import spearmanr

d = add_gid(map_class(load("e03")))
d["mech"] = mech_label(d)
d.loc[d.mech_kind == "null", "mech"] = "null"
d["real"] = d.graph_kind.isin(["egofb", "stanford3"])
syn = d[~d.real].copy()
EST = ["DM", "Hajek75", "OLS_lin_f", "OLS_lin_s", "OLS_eng", "Ridge_eng", "Oracle"]
out = {}


def class_of(rel, sign):
    s = np.where(np.isnan(sign), 1.0, sign)
    return np.where((rel <= .25) & (s >= .9), "works", np.where((rel > .5) | (s < .75), "fails", "marginal"))


def cell_stats(x, keys):
    t = x.groupby(keys).agg(n_cells=("relrmse", "size"), median_relrmse=("relrmse", "median"), median_sign=("sign_ok", "median"),
                            median_rmse=("rmse", "median"), median_absbias=("bias", lambda v: v.abs().median()),
                            share_works=("map_class", lambda v: (v == "works").mean()), share_fails=("map_class", lambda v: (v == "fails").mean()),
                            share_accurate=("accurate_prereg", "mean")).reset_index()
    t["class_of_median"] = class_of(t.median_relrmse.values, t.median_sign.values)
    t["strict_accurate_of_median"] = (t.median_rmse <= .25) & (t.median_absbias <= .15)
    return t


# synthetic-only map table (the statistic Fig 3a prints; e03_map_table.csv from a03_map.py pools the two real graphs into the medians)
ts = cell_stats(syn, ["mech", "mech_gamma", "estimator"])
ts.to_csv(os.path.join(OUT, "e03_map_table_synthetic.csv"), index=False)
full = d.groupby(["mech", "mech_gamma", "estimator"]).agg(rel=("relrmse", "median"), sg=("sign_ok", "median")).reset_index()
full["cls_all"] = class_of(full.rel.values, full.sg.values)
cmp_ = ts.merge(full, on=["mech", "mech_gamma", "estimator"])
out["synthetic_vs_pooled_table"] = dict(n_rows=len(cmp_), n_class_differs=int((cmp_.class_of_median != cmp_.cls_all).sum()),
                                        differing=cmp_[cmp_.class_of_median != cmp_.cls_all][["mech", "mech_gamma", "estimator", "class_of_median", "cls_all"]].to_dict("records"))

# (a) by sigma; graphs with all three noise levels only (ER d = 30 has sigma = 1 only), so the cell mix is the same at every sigma
g3 = syn[syn.sigma.isin([0.5, 1.0, 2.0])]
g3 = g3[g3.groupby("gid").sigma.transform("nunique") == 3]
g3 = g3.assign(rel_delta=g3.rmse / 1.0)
g3["class_delta"] = class_of(g3.rel_delta.values, g3.sign_ok.values)
rows = []
for (s, e), x in g3.groupby(["sigma", "estimator"]):
    rows.append(dict(sigma=s, estimator=e, n_cells=len(x), median_ysd=float(x.ysd.median()), median_rmse=float(x.rmse.median()),
                     median_relrmse=float(x.relrmse.median()), share_works=float((x.map_class == "works").mean()), share_fails=float((x.map_class == "fails").mean()),
                     median_rel_delta=float(x.rel_delta.median()), share_works_scale_delta=float((x.class_delta == "works").mean()),
                     share_fails_scale_delta=float((x.class_delta == "fails").mean()), share_accurate_prereg=float(x.accurate_prereg.mean())))
A = pd.DataFrame(rows)
A.to_csv(os.path.join(OUT, "e03_by_sigma.csv"), index=False)
rk = {}
for s, x in A.groupby("sigma"):
    x = x.set_index("estimator")
    rk[str(s)] = dict(order_by_share_works=x.share_works.sort_values(ascending=False).index.tolist()[:5],
                      order_by_share_works_scale_delta=x.share_works_scale_delta.sort_values(ascending=False).index.tolist()[:5])
out["by_sigma"] = dict(n_graph_configs=int(g3.gid.nunique()), top5=rk,
                       olslinf=A[A.estimator == "OLS_lin_f"].set_index("sigma")[["median_ysd", "median_relrmse", "share_works", "share_works_scale_delta", "median_rmse"]].round(3).to_dict("index"),
                       dm=A[A.estimator == "DM"].set_index("sigma")[["median_relrmse", "share_works", "share_works_scale_delta"]].round(3).to_dict("index"),
                       oracle=A[A.estimator == "Oracle"].set_index("sigma")[["median_relrmse", "share_works", "share_works_scale_delta"]].round(3).to_dict("index"))
# does the ordering of the estimators by share of working cells survive the scale? (Spearman over the 12 estimators)
out["by_sigma"]["spearman_works_share_scale_max_vs_delta"] = {str(s): float(spearmanr(x.share_works, x.share_works_scale_delta)[0]) for s, x in A.groupby("sigma")}
# paired: raw RMSE does not depend on the scale; how does it vary with sigma (median ratio of rmse at sigma 2 over sigma 0.5, same graph/mechanism/gamma/estimator)
pv = g3.pivot_table(index=["gid", "mech", "mech_gamma", "estimator"], columns="sigma", values="rmse")
out["by_sigma"]["median_rmse_ratio_sigma2_over_0.5"] = pv[2.0].div(pv[0.5]).groupby("estimator").median().round(3).to_dict()

# (b) per mechanism; Chin-linear against Hajek75 and DM, cell by cell (same graph, mechanism, gamma, sigma)
w = syn.pivot_table(index=["gid", "mech", "mech_gamma", "sigma"], columns="estimator", values="rmse")
w["lin_over_h75"] = w.OLS_lin_f / w.Hajek75
w["lin_over_dm"] = w.OLS_lin_f / w.DM
B = w.reset_index().groupby(["mech", "mech_gamma"]).agg(n_cells=("lin_over_h75", "size"), share_worse_than_hajek75=("lin_over_h75", lambda v: float((v > 1).mean())),
                                                      share_worse_than_dm=("lin_over_dm", lambda v: float((v > 1).mean())),
                                                      median_ratio_vs_hajek75=("lin_over_h75", "median"), median_ratio_vs_dm=("lin_over_dm", "median")).reset_index()
B.to_csv(os.path.join(OUT, "e03_linf_vs_baselines.csv"), index=False)
out["linf_vs_baselines"] = dict(
    cells_worse_than_hajek75=int((w.lin_over_h75 > 1).sum()), cells_worse_than_dm=int((w.lin_over_dm > 1).sum()), n_cells=int(len(w)),
    mech_gamma_where_median_worse_than_hajek75=B[B.median_ratio_vs_hajek75 > 1][["mech", "mech_gamma", "median_ratio_vs_hajek75"]].round(3).to_dict("records"),
    mech_gamma_where_median_worse_than_dm=B[B.median_ratio_vs_dm > 1][["mech", "mech_gamma", "median_ratio_vs_dm"]].round(3).to_dict("records"))
M = syn.groupby(["mech", "estimator"]).relrmse.median().unstack()[EST].round(3)  # pooled over gamma and sigma
M.to_csv(os.path.join(OUT, "e03_median_relrmse_by_mechanism.csv"))
out["median_relrmse_by_mechanism_pooled_gamma"] = M.to_dict("index")

# (c) strict criterion
share = syn.groupby("estimator").agg(share_works=("map_class", lambda v: (v == "works").mean()), share_accurate_prereg=("accurate_prereg", "mean"),
                                     share_sign_reliable=("sign_reliable", "mean")).reset_index()
share.to_csv(os.path.join(OUT, "e03_works_vs_accurate_share.csv"), index=False)
out["strict"] = dict(
    spearman_estimator_order=float(spearmanr(share.share_works, share.share_accurate_prereg)[0]),
    top5_works=share.sort_values("share_works", ascending=False).estimator.tolist()[:5],
    top5_accurate_prereg=share.sort_values("share_accurate_prereg", ascending=False).estimator.tolist()[:5],
    shares={r.estimator: [round(r.share_works, 3), round(r.share_accurate_prereg, 3)] for r in share.itertuples()},
    rows_where_class_of_median_works_but_not_strict=int(((ts.class_of_median == "works") & ~ts.strict_accurate_of_median).sum()),
    rows=int(len(ts)),
    olslinf_vs_hajek75_by_row=dict(
        n_rows_strict_better_hajek75=int(((ts[ts.estimator == "Hajek75"].set_index(["mech", "mech_gamma"]).share_accurate) >
                                           (ts[ts.estimator == "OLS_lin_f"].set_index(["mech", "mech_gamma"]).share_accurate)).sum()),
        n_rows_works_better_hajek75=int(((ts[ts.estimator == "Hajek75"].set_index(["mech", "mech_gamma"]).share_works) >
                                          (ts[ts.estimator == "OLS_lin_f"].set_index(["mech", "mech_gamma"]).share_works)).sum())))

# (d) real vs matched synthetic (sigma = 1): class of the real cell against the class of the median synthetic cell with the same mechanism, gamma, estimator
s1 = cell_stats(syn[syn.sigma == 1.0], ["mech", "mech_gamma", "estimator"]).set_index(["mech", "mech_gamma", "estimator"])
rl = d[d.real & (d.sigma == 1.0)]
rows = []
for r in rl.itertuples():
    k = (r.mech, r.mech_gamma, r.estimator)
    if k not in s1.index:
        continue
    q = s1.loc[k]
    rows.append(dict(graph=r.graph_kind, mech=r.mech, mech_gamma=r.mech_gamma, estimator=r.estimator, real_relrmse=r.relrmse, real_class=r.map_class,
                     syn_median_relrmse=q.median_relrmse, syn_class=q.class_of_median, syn_n_graphs=int(q.n_cells), same_class=r.map_class == q.class_of_median))
Rl = pd.DataFrame(rows)
Rl.to_csv(os.path.join(OUT, "e03_real_vs_synthetic_cells.csv"), index=False)
Rl[~Rl.same_class].to_csv(os.path.join(OUT, "e03_real_class_differs.csv"), index=False)
summ = {}
for scope, sub in (("all 12 estimators", Rl), ("7 main estimators", Rl[Rl.estimator.isin(EST)])):
    for g, x in sub.groupby("graph"):
        summ[f"{scope}|{g}"] = dict(n=len(x), same_class=float(x.same_class.mean()), spearman=float(spearmanr(x.real_relrmse, x.syn_median_relrmse, nan_policy="omit")[0]),
                                    median_abs_log_ratio=float(np.nanmedian(np.abs(np.log(x.real_relrmse / x.syn_median_relrmse)))),
                                    real_works_syn_not=int(((x.real_class == "works") & (x.syn_class != "works")).sum()),
                                    syn_works_real_not=int(((x.real_class != "works") & (x.syn_class == "works")).sum()),
                                    real_fails_syn_not=int(((x.real_class == "fails") & (x.syn_class != "fails")).sum()),
                                    syn_fails_real_not=int(((x.real_class != "fails") & (x.syn_class == "fails")).sum()))
out["real_vs_matched_synthetic_E3"] = summ
out["real_vs_matched_synthetic_E3_by_estimator"] = {f"{g}|{e}": [int(x.same_class.sum()), len(x)] for (g, e), x in Rl[Rl.estimator.isin(EST)].groupby(["graph", "estimator"])}
out["note_E5_real_vs_synthetic"] = ("summary/c5_graphs.json real_vs_synthetic compares E5 cells (n = 4000 synthetic graphs, gamma = 1, 8 mechanisms; matched on mechanism x estimator; "
                                    "class by relative RMSE only, no sign criterion), not the E3 map.")

# (e) coverage of 95 % intervals by cell type; E8 (R = 200; Bernoulli and Louvain GCR, rho in {0, 0.5}) and E1 (Bernoulli, correct linear model, R = 1000)
e8 = add_gid(load("e08"))
e8["ratio"] = e8.bias.abs() / e8.sd
e8["cell_type"] = np.where(e8.design_type == "bern", "Bernoulli", "GCR (Louvain)") + ", rho=" + e8.rho.astype(str)
METH = {"HC1": "se_hc", "cluster-robust CR1": "se_cl", "unit bootstrap": "boot_u", "cluster bootstrap": "boot_c"}
rows = []
for scope, sub in (("|bias|/SD < 0.25", e8[e8.ratio < .25]), ("all cells", e8)):
    for ct, x in sub.groupby("cell_type"):
        r = dict(grid="E8", scope=scope, cell_type=ct, n_rows=len(x), n_cells=int(x.cell.nunique()))
        for m, k in METH.items():
            r[m] = float(x["cover_" + k].mean())
        r["mc_se_one_coverage"] = float(np.sqrt(.95 * .05 / e8.R.max()))
        r["median_|bias|/SD"] = float(x.ratio.median())
        rows.append(r)
e1 = add_gid(load("e01"))
e1 = e1[e1.estimator == "OLS_lin_f"]
for rho, x in e1.groupby("rho"):
    if rho in (0.0, 0.5):
        rows.append(dict(grid="E1", scope="correct model, Bernoulli", cell_type=f"Bernoulli, rho={rho}", n_rows=len(x), n_cells=int(x.cell.nunique()),
                         **{"HC1": float(x.cover_se_hc.mean()), "cluster-robust CR1": float(x.cover_se_cl.mean())}, mc_se_one_coverage=float(np.sqrt(.95 * .05 / x.R.max()))))
Cv = pd.DataFrame(rows)
Cv.to_csv(os.path.join(OUT, "e08_coverage_by_cell_type.csv"), index=False)
out["coverage_by_cell_type"] = Cv.round(3).to_dict("records")
out["note_hc1_under_gcr"] = ("Under GCR the assignment is drawn per cluster, so residuals of units in one cluster are dependent through the shared assignment; HC1 (unit-level sandwich) "
                             "ignores that dependence, i.e. it is a misspecified interval under GCR. CR1 clusters on the design clusters (Louvain for GCR; Louvain clusters of the graph under Bernoulli).")
save("c3_views.json", out)
print(json.dumps(out, indent=1, default=float)[:9000])
