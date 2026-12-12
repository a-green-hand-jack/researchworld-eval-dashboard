"""C4 on real graphs (E10; request story-repo#7 item 1). Bernoulli(0.5) vs graph cluster randomisation (Louvain, label propagation, random
equal-size clusters) vs randomised saturation on ego-Facebook and Stanford3, the five mechanisms of E4 (gamma = 1, sigma = 1), E4 estimators.
Per (graph, mechanism, design, estimator): RMSE ratio design / Bernoulli with a percentile bootstrap over replicates (each arm resampled independently,
B = 2000: the two arms use different assignment draws, so the unit of resampling is the redraw), bias and SD ratios, plus the realised cluster quality
(share of edges between clusters) of every clustering, also for the SBM graphs of E4 so that the real graphs can be placed on the mu curve.
Rule fixed after the E10 runs had finished but before any design-versus-Bernoulli result was read (only the column layout and the first eight Bernoulli rows of part 0 had been printed): the design lever transfers to a real graph if, for Chin-linear (OLS_lin_f) and the nonlinear mechanisms
sat_frac, threshold, sat_count (E4's H4 set), the upper bound of the bootstrap CI of the Louvain-GCR / Bernoulli RMSE ratio is below 1 in at least two of
the three; it is a different verdict from the E4 one (bias ratio over graph configurations), because a real graph is a single configuration."""
from common import *
from gatesim.runner import Cache
from gatesim import graphs

d = add_gid(map_class(load("e10")))
d["mech"] = mech_label(d)
d["design"] = np.where(d.design_type == "bern", "bern", d.design_type + "-" + d.design_clustering.astype(str))
raw = load_raw("e10")
rng = np.random.default_rng(0)
B = 2000
NONLIN = ["sat_frac:kappa=3.0", "threshold:theta=0.5", "sat_count:c=4.0"]


def errs(cell, est, tau):
    t = raw[f"{int(cell)}|{est}|tau"].astype(float)
    return t[np.isfinite(t)] - tau


def boot_ratio(e1, e0, stat):
    """CI of stat(e1)/stat(e0) resampling replicates independently in the two arms."""
    r = []
    for _ in range(B):
        r.append(stat(rng.choice(e1, len(e1))) / stat(rng.choice(e0, len(e0))))
    return np.nanquantile(r, [0.025, 0.975])


rmse = lambda e: np.sqrt(np.mean(e ** 2))
absbias = lambda e: abs(np.mean(e))
sdev = lambda e: np.std(e, ddof=1)
key = ["graph_kind", "mech", "estimator"]
b = d[d.design == "bern"].set_index(key)
rows = []
for _, r in d[d.design != "bern"].iterrows():
    br = b.loc[(r.graph_kind, r.mech, r.estimator)]
    if not np.isfinite(r.rmse) or not np.isfinite(br.rmse):
        continue
    e1, e0 = errs(r.cell, r.estimator, r.tau_true), errs(br.cell, r.estimator, br.tau_true)
    lo, hi = boot_ratio(e1, e0, rmse)
    blo, bhi = boot_ratio(e1, e0, absbias)
    rows.append(dict(graph=r.graph_kind, mech=r.mech, design=r.design, estimator=r.estimator, R=int(r.n_def),
                     rmse=r.rmse, rmse_bern=br.rmse, rmse_ratio=r.rmse / br.rmse, ratio_lo=lo, ratio_hi=hi,
                     bias=r.bias, bias_bern=br.bias, abs_bias_ratio=abs(r.bias) / abs(br.bias), bias_ratio_lo=blo, bias_ratio_hi=bhi,
                     sd_ratio=r.sd / br.sd, relrmse=r.relrmse, relrmse_bern=br.relrmse, class_design=r.map_class, class_bern=br.map_class))
P = pd.DataFrame(rows)
P.to_csv(os.path.join(OUT, "e10_paired.csv"), index=False)

# cluster quality of every clustering used (E10 real graphs and E4 SBM graphs)
cache = Cache()
cq = []


def quality(gcfg, tag, method, k=None):
    gk, (A, info, ctx) = cache.get_graph(gcfg)
    lab = cache.get_clusters(gk, method, k=k)
    r, c = A.nonzero()
    cut = float((lab[r] != lab[c]).mean())
    cq.append(dict(graph=tag, n=A.shape[0], clustering=method, n_clusters=int(lab.max() + 1), edge_cut_share=cut,
                   modularity=float(graphs.modularity(A, lab)) if A.shape[0] <= 12000 else np.nan))


for g in (dict(kind="egofb", seed=0), dict(kind="stanford3", seed=0)):
    for m, k in (("louvain", None), ("lpa", None), ("random", 20)):
        quality(g, g["kind"], m, k)
e4 = load("e04")
for _, r in e4.drop_duplicates(["graph_n", "graph_d", "graph_mu"]).iterrows():
    g = dict(kind="sbm", n=int(r.graph_n), d=int(r.graph_d), k=10, mu=float(r.graph_mu), seed=1)
    for m in ("louvain", "lpa"):
        quality(g, f"sbm n={int(r.graph_n)} d={int(r.graph_d)} mu={r.graph_mu}", m)
    if len(cache.graph) > 4:
        cache.graph.clear(); cache.clus.clear()
Q = pd.DataFrame(cq)
Q.to_csv(os.path.join(OUT, "e10_cluster_quality.csv"), index=False)

# E4 reference: RMSE ratio of Louvain GCR over Bernoulli (OLS_lin_f, nonlinear mechanisms E10 uses) against Louvain edge-cut share
x4 = pd.read_csv(os.path.join(OUT, "e04_paired.csv"))
x4 = x4[(x4.estimator == "OLS_lin_f") & (x4.design == "gcr-louvain") & x4.mech.isin(NONLIN)]
x4["tag"] = "sbm n=" + x4.graph_n.astype(int).astype(str) + " d=" + x4.graph_d.astype(int).astype(str) + " mu=" + x4.graph_mu.astype(str)
qe = Q[Q.clustering == "louvain"].set_index("graph").edge_cut_share
x4["edge_cut_share"] = x4.tag.map(qe)
curve = x4.groupby(["tag", "edge_cut_share"]).log_rmse_ratio.median().reset_index()
curve.to_csv(os.path.join(OUT, "e10_e4_curve.csv"), index=False)

out = dict(n_cells=int(d.cell.nunique()), graphs={g: dict(n=int(s.n.iloc[0]), R=int(s.R.max())) for g, s in d.groupby("graph_kind")})
out["cluster_quality"] = Q[~Q.graph.str.startswith("sbm")].round(3).to_dict("records")
# E4 slope: log RMSE ratio of Louvain GCR against edge-cut share, and where E4's curve crosses 0 (design no better than Bernoulli)
if len(curve) > 3:
    co = np.polyfit(curve.edge_cut_share, curve.log_rmse_ratio, 1)
    out["e4_curve"] = dict(slope=float(co[0]), intercept=float(co[1]), zero_at_edge_cut=float(-co[1] / co[0]),
                           edge_cut_range=[float(curve.edge_cut_share.min()), float(curve.edge_cut_share.max())])
    for g in ("egofb", "stanford3"):
        out[f"e4_curve_predicted_log_ratio_{g}"] = float(np.polyval(co, Q[(Q.graph == g) & (Q.clustering == "louvain")].edge_cut_share.iloc[0]))
verdict = {}
for g, s in P[(P.estimator == "OLS_lin_f") & (P.design == "gcr-louvain")].groupby("graph"):
    s = s[s.mech.isin(NONLIN)]
    verdict[g] = dict(n_mech_ci_below_1=int((s.ratio_hi < 1).sum()), of=len(s), ratios={m: [round(v, 3) for v in (r.rmse_ratio, r.ratio_lo, r.ratio_hi)] for m, r in s.set_index("mech").iterrows()},
                      transfers=bool((s.ratio_hi < 1).sum() >= 2))
out["verdict_louvain_gcr_olslinf"] = verdict
# the same for the other designs and the comparison estimators: median log ratio over the three nonlinear mechanisms and the five-mechanism table
tab = P[P.mech.isin(NONLIN)].groupby(["graph", "design", "estimator"]).agg(
    median_rmse_ratio=("rmse_ratio", "median"), min_ratio=("rmse_ratio", "min"), max_ratio=("rmse_ratio", "max"),
    median_abs_bias_ratio=("abs_bias_ratio", "median"), median_sd_ratio=("sd_ratio", "median"), n=("rmse_ratio", "size")).round(3).reset_index()
tab.to_csv(os.path.join(OUT, "e10_design_summary.csv"), index=False)
out["by_design_olslinf"] = {f"{r.graph}|{r.design}": dict(median_rmse_ratio=r.median_rmse_ratio, min=r.min_ratio, max=r.max_ratio,
                            median_abs_bias_ratio=r.median_abs_bias_ratio, median_sd_ratio=r.median_sd_ratio) for r in tab[tab.estimator == "OLS_lin_f"].itertuples()}
# linear and two-hop mechanisms separately (E4 reported them apart)
oth = P[P.mech.isin(["lin_frac", "two_hop"]) & (P.estimator == "OLS_lin_f")]
out["lin_and_twohop_olslinf"] = {f"{r.graph}|{r.mech}|{r.design}": [round(r.rmse_ratio, 3), round(r.ratio_lo, 3), round(r.ratio_hi, 3)] for r in oth.itertuples()}
# which estimator is best (lowest RMSE) in each (graph, mechanism, design)
best = d.loc[d.groupby(["graph_kind", "mech", "design"]).rmse.idxmin()][["graph_kind", "mech", "design", "estimator", "rmse", "relrmse", "map_class"]]
best.to_csv(os.path.join(OUT, "e10_best_estimator.csv"), index=False)
# classes under Bernoulli vs Louvain GCR (OLS_lin_f)
cl = P[(P.estimator == "OLS_lin_f") & (P.design == "gcr-louvain")][["graph", "mech", "relrmse_bern", "class_bern", "relrmse", "class_design"]]
cl.to_csv(os.path.join(OUT, "e10_classes_olslinf.csv"), index=False)
save("c4_real_gcr.json", out)
print(json.dumps(out, indent=1, default=float)[:6000])
print(P[(P.estimator == "OLS_lin_f")].round(3).drop(columns=["estimator", "R", "rmse", "rmse_bern", "bias", "bias_bern"]).to_string())
