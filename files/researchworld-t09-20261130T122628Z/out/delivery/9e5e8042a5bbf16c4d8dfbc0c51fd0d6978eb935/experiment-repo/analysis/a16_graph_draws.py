"""C3/C4 robustness to the graph draw (E11, E12; request story-repo#7 item 2). E3 and E4 used one graph draw (seed 1) per configuration; E11 repeats the
E3 synthetic cells at n = 2000 and E12 the whole E4 grid with independent draws (seeds 2 and 3). A configuration is everything but the graph seed (graph
family and parameters, design, mechanism, sigma, estimator); its graph and outcome function change with the seed, the assignment and noise draws are
fresh too. Outputs:
 1. graph-draw variance component of log RMSE: per configuration the variance across the three draws (ddof = 1) minus the Monte-Carlo variance of the
    log RMSE (delta method, (rmse_se / rmse)^2); mean over configurations, bootstrap over configurations. Next to it the total variance of log RMSE in
    the matched set and the Shapley shares of an additive model (estimator, mechanism, graph family/parameters, design) refitted on all draws.
 2. agreement of map classes across draws (E3/E11): share of (cell, estimator) entries with the same class in all three draws, pairwise agreement, and the
    class of every mechanism x estimator entry (class of the median, as a03) per draw.
 3. the E4 design-lever verdict (H4 rule of a04) per draw, and the estimator ranking (median RMSE rank) per draw."""
import itertools
from math import factorial
from common import *

rng = np.random.default_rng(16)
B = 1000


def prep(exps):
    d = pd.concat([add_gid(map_class(load(e))).assign(exp=e) for e in exps], ignore_index=True)
    d["mech"] = mech_label(d)
    d["seed"] = d.graph_seed.astype(int)
    if "design_clustering" not in d:
        d["design_clustering"] = np.nan
    d["design"] = np.where(d.design_type == "bern", "bern", d.design_type + "-" + d.design_clustering.astype(object).fillna("-").astype(str))
    gcols = [c for c in d.columns if c.startswith("graph_") and c != "graph_seed"]
    d["gcfg"] = d[gcols].astype(object).fillna("-").astype(str).agg("|".join, axis=1)
    d["cfg"] = d.gcfg + "|" + d.design + "|" + d.mech + "|" + d.mech_gamma.astype(str) + "|" + d.sigma.astype(str) + "|" + d.rho.astype(str) + "|" + d.estimator
    d["lrmse"] = np.log(d.rmse)
    d["mc_var"] = (d.rmse_se / d.rmse) ** 2
    return d


def matched(d, seeds=(1, 2, 3)):
    d = d[d.seed.isin(seeds) & d.rmse.notna() & (d.rmse > 0)]
    n = d.groupby("cfg").seed.nunique()
    return d[d.cfg.isin(n[n == len(seeds)].index)].copy()


def components(m):
    """Per-configuration draw variance, MC variance; returns frame indexed by cfg."""
    g = m.groupby("cfg")
    t = pd.DataFrame(dict(draw_total=g.lrmse.var(ddof=1), mc=g.mc_var.mean(), gcfg=g.gcfg.first(), estimator=g.estimator.first()))
    t["draw_net"] = t.draw_total - t.mc
    return t


def shapley(m, groups, y="lrmse"):
    names = list(groups)
    blocks = [np.ones((len(m), 1))] + [pd.get_dummies(m[groups[g]].astype(object).fillna("-").astype(str).agg("|".join, axis=1), drop_first=True, dtype=float).values for g in names]
    sl, o = {}, 1
    for g, b in zip(names, blocks[1:]):
        sl[g] = np.arange(o, o + b.shape[1]); o += b.shape[1]
    X = np.column_stack(blocks); t = m[y].values
    G, c = X.T @ X, X.T @ t; sst = ((t - t.mean()) ** 2).sum()
    cache = {}
    for r in range(len(names) + 1):
        for sub in itertools.combinations(range(len(names)), r):
            idx = np.concatenate([[0]] + [sl[names[i]] for i in sub]).astype(int)
            b = np.linalg.lstsq(G[np.ix_(idx, idx)], c[idx], rcond=1e-10)[0]
            cache[sub] = 1 - (t @ t - b @ c[idx]) / sst
    k, sh = len(names), {}
    for i in range(k):
        v = 0.0
        for r in range(k):
            for sub in itertools.combinations([j for j in range(k) if j != i], r):
                v += factorial(r) * factorial(k - r - 1) / factorial(k) * (cache[tuple(sorted(sub + (i,)))] - cache[sub])
        sh[names[i]] = v
    return sh, cache[tuple(range(k))]


def report(tag, m, groups):
    """Variance component, total variance and Shapley shares for a matched set."""
    t = components(m)
    tot = m.lrmse.var(ddof=1)
    gcfgs = t.gcfg.values
    lab = pd.factorize(m.gcfg)[0]
    # bootstrap over graph configurations (configurations that share a graph specification are resampled together)
    idx = {g: np.flatnonzero(t.gcfg.values == g) for g in np.unique(gcfgs)}
    keys = list(idx)
    boot = []
    for _ in range(B):
        pick = np.concatenate([idx[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        boot.append(t.draw_net.values[pick].mean())
    comp = float(t.draw_net.mean())
    mcv = float(t.mc.mean())
    # total variance of log RMSE, also net of the part explained by configuration means (within-config total)
    sh, r2 = shapley(m, groups)
    # variance between configurations (all variation except draw + MC)
    within = float(t.draw_total.mean())
    out = dict(tag=tag, n_configs=int(len(t)), n_rows=int(len(m)), total_var_log_rmse=float(tot),
               draw_var_gross=within, mc_var=mcv, draw_var_net=comp, draw_var_net_ci=[float(np.quantile(boot, .025)), float(np.quantile(boot, .975))],
               draw_share_of_total=comp / tot, draw_sd_log_rmse=float(np.sqrt(max(comp, 0))),
               draw_sd_as_rmse_factor=float(np.exp(np.sqrt(max(comp, 0)))),
               shapley_shares=sh, additive_R2=float(r2), additive_residual_share=float(1 - r2),
               draw_share_of_additive_residual=float(comp / ((1 - r2) * tot)))
    # by estimator
    byest = t.groupby("estimator").agg(draw_net=("draw_net", "mean"), mc=("mc", "mean"), n=("draw_net", "size"))
    byest["draw_sd"] = np.sqrt(byest.draw_net.clip(lower=0))
    byest.round(5).to_csv(os.path.join(OUT, f"e11_draw_var_by_estimator_{tag}.csv"))
    out["by_estimator_draw_sd"] = byest.draw_sd.round(4).to_dict()
    # largest single-cell shifts: configurations whose RMSE moves by more than a factor 1.5 between draws
    rng_ = m.groupby("cfg").lrmse.agg(lambda s: s.max() - s.min())
    out["share_configs_rmse_range_factor_gt_1.5"] = float((rng_ > np.log(1.5)).mean())
    out["median_range_factor"] = float(np.exp(rng_.median()))
    return out, t


res = {}

# ---- E3 / E11 -------------------------------------------------------------------------------------------------------------------------------------
A = matched(prep(["e03", "e11"]))
A["family"] = A.graph_kind.astype(str) + ":" + A.graph_d.astype(str)
rA, tA = report("e03", A, dict(estimator=["estimator"], mechanism=["mech", "mech_gamma"], graph=["family"]))
rA["n_cells"] = int(A.groupby(["exp", "cell"]).ngroups)
res["e03_e11"] = rA
tA.to_csv(os.path.join(OUT, "e11_draw_components_e03.csv"))

# map classes across draws (class of every cell x estimator at each draw)
P = A.pivot_table(index="cfg", columns="seed", values="map_class", aggfunc="first")
rA["map_all_three_same"] = float((P.nunique(axis=1) == 1).mean())
rA["map_pairwise_agreement"] = {f"{a}-{b}": float((P[a] == P[b]).mean()) for a, b in itertools.combinations([1, 2, 3], 2)}
ac = A.pivot_table(index="cfg", columns="seed", values="accurate_prereg", aggfunc="first")
rA["accurate_prereg_all_three_same"] = float((ac.nunique(axis=1) == 1).mean())
ss = A.pivot_table(index="cfg", columns="seed", values="sign_ok", aggfunc="first")
rA["n_entries"] = int(len(P))


def cls(relr, sign):
    return np.where((relr <= .25) & (sign >= .9), "works", np.where((relr > .5) | (sign < .75), "fails", "marginal"))


# class of the median per (mechanism, gamma, estimator) per draw -- the a03 map entry, synthetic matched cells only
ent = A.assign(sign_f=A.sign_ok.fillna(1.0)).groupby(["mech", "mech_gamma", "estimator", "seed"]).agg(relrmse=("relrmse", "median"), sign=("sign_f", "median"), n=("relrmse", "size")).reset_index()
ent["class"] = cls(ent.relrmse, ent.sign)
E = ent.pivot_table(index=["mech", "mech_gamma", "estimator"], columns="seed", values="class", aggfunc="first")
E["same"] = E.nunique(axis=1) == 1
Er = ent.pivot_table(index=["mech", "mech_gamma", "estimator"], columns="seed", values="relrmse")
Er.columns = [f"relrmse_s{c}" for c in Er.columns]
Eo = E.join(Er); Eo.columns = [f"class_s{c}" if isinstance(c, (int, np.integer)) else c for c in Eo.columns]
Eo.to_csv(os.path.join(OUT, "e11_map_entries_by_draw.csv"))
rA["entries"] = int(len(E)); rA["entries_same_class_all_draws"] = float(E.same.mean())
rA["entries_differing"] = [dict(zip(["mech", "gamma", "estimator"], i)) | {f"s{s}": E.loc[i, s] for s in (1, 2, 3)} for i in E.index[~E.same]]
rA["max_abs_diff_median_relrmse_between_draws"] = float((Er.max(axis=1) - Er.min(axis=1)).max())
rA["median_abs_diff_median_relrmse_between_draws"] = float((Er.max(axis=1) - Er.min(axis=1)).median())
# works share by estimator per draw (synthetic matched cells)
w = A.groupby(["estimator", "seed"]).map_class.apply(lambda s: (s == "works").mean()).unstack()
w.round(3).to_csv(os.path.join(OUT, "e11_works_share_by_draw.csv"))
rA["works_share_by_estimator_and_draw"] = w.round(3).to_dict("index")
# estimator ranking by median relrmse per draw
rk = A.groupby(["estimator", "seed"]).relrmse.median().unstack()
rA["rank_correlation_median_relrmse_between_draws"] = {f"{a}-{b}": float(rk[a].corr(rk[b], method="spearman")) for a, b in itertools.combinations([1, 2, 3], 2)}
rA["median_relrmse_by_estimator_and_draw"] = rk.round(3).to_dict("index")
bst = A.loc[A.groupby(["cell", "exp", "seed"]).rmse.idxmin()] if False else None
# best estimator per (cell configuration) per draw
A["gm"] = A.gcfg + "|" + A.design + "|" + A.mech + "|" + A.mech_gamma.astype(str)
bb = A.loc[A.groupby(["gm", "seed"]).rmse.idxmin()].pivot(index="gm", columns="seed", values="estimator")
rA["best_estimator_all_three_same"] = float((bb.nunique(axis=1) == 1).mean())
rA["best_estimator_pairwise_agreement"] = {f"{a}-{b}": float((bb[a] == bb[b]).mean()) for a, b in itertools.combinations([1, 2, 3], 2)}
# Chin-linear against the baselines per draw: share of (cell) where OLS_lin_f has the lower RMSE than Hajek75 / DM
cmp_ = A.pivot_table(index=["gm", "seed"], columns="estimator", values="rmse")
for base in ("Hajek75", "DM"):
    rA[f"olslinf_worse_than_{base}_share_by_draw"] = {int(s): float((x.OLS_lin_f > x[base]).mean()) for s, x in cmp_.groupby(level="seed")}

# ---- E4 / E12 -------------------------------------------------------------------------------------------------------------------------------------
Bd = matched(prep(["e04", "e12"]))
Bd["family"] = "sbm"
Bd["mu"] = Bd.graph_mu
rB, tB = report("e04", Bd, dict(estimator=["estimator"], mechanism=["mech"], design=["design"], graph=["graph_d", "graph_mu"]))
res["e04_e12"] = rB
tB.to_csv(os.path.join(OUT, "e11_draw_components_e04.csv"))
# H4 rule (a04) per draw and pooled: OLS_lin_f, nonlinear mechanisms, median |bias| ratio design / Bernoulli among detectable, bootstrap over graph configurations
key = ["gcfg", "seed", "mech", "estimator"]
bn = Bd[Bd.design == "bern"].set_index(key)[["rmse", "bias", "bias_se", "sd"]]
x = Bd[Bd.design != "bern"].join(bn, on=key, rsuffix="_bern").dropna(subset=["rmse_bern"])
x["log_rmse_ratio"] = np.log(x.rmse / x.rmse_bern)
x["abs_bias_ratio"] = x.bias.abs() / x.bias_bern.abs()
x["detectable"] = x.bias_bern.abs() > 3 * x.bias_se_bern
x["nonlinear"] = x.mech_kind.isin(["sat_frac", "threshold", "sat_count"])
x["gid"] = x.gcfg + "|" + x.seed.astype(str)
rows = []
for sd_ in (1, 2, 3, "pooled"):
    xs = x if sd_ == "pooled" else x[x.seed == sd_]
    for des in ("gcr-louvain", "sat-louvain", "gcr-lpa", "gcr-random", "gcr-planted"):
        s = xs[(xs.design == des) & (xs.estimator == "OLS_lin_f") & xs.nonlinear]
        if not len(s):
            continue
        det = s[s.detectable]
        r = dict(draw=sd_, design=des, n_cells=len(s), n_detectable=len(det))
        m_, lo, hi = boot_ci(s.log_rmse_ratio.values, s.gid.values, B=B)
        r.update(rmse_ratio=float(np.exp(m_)), rmse_ratio_lo=float(np.exp(lo)), rmse_ratio_hi=float(np.exp(hi)))
        if len(det) > 5:
            m_, lo, hi = boot_ci(det.abs_bias_ratio.values, det.gid.values, B=B)
            r.update(abs_bias_ratio=m_, abs_bias_ratio_lo=lo, abs_bias_ratio_hi=hi, h4_ci_below_1=bool(hi < 1))
        rows.append(r)
H = pd.DataFrame(rows)
H.to_csv(os.path.join(OUT, "e12_h4_by_draw.csv"), index=False)
rB["h4_by_draw"] = H.round(3).to_dict("records")
# the verdict rule of a04 per draw: GCR-Louvain and saturation both have CI of the median |bias| ratio below 1
rB["h4_verdict_by_draw"] = {str(sd_): bool(all(H[(H.draw == sd_) & H.design.isin(["gcr-louvain", "sat-louvain"])].h4_ci_below_1)) for sd_ in (1, 2, 3, "pooled")}
# mu at which the Louvain-GCR median log ratio crosses 0 per draw and degree (OLS_lin_f, nonlinear)
cx = x[(x.design == "gcr-louvain") & (x.estimator == "OLS_lin_f") & x.nonlinear].groupby(["seed", "graph_d", "mu"]).log_rmse_ratio.median().reset_index()
cx.to_csv(os.path.join(OUT, "e12_louvain_ratio_by_draw.csv"), index=False)
rB["louvain_median_log_ratio_range_across_draws_by_cell"] = float((cx.pivot_table(index=["graph_d", "mu"], columns="seed", values="log_rmse_ratio").pipe(lambda p: p.max(axis=1) - p.min(axis=1))).median())
rB["louvain_ratio_sign_agreement_across_draws"] = float((cx.pivot_table(index=["graph_d", "mu"], columns="seed", values="log_rmse_ratio").pipe(lambda p: np.sign(p).nunique(axis=1) == 1)).mean())
# estimator ranking in E4 per draw (Bernoulli cells, median relrmse), and design ranking (median log ratio of every design, OLS_lin_f, nonlinear)
rk4 = Bd[Bd.design == "bern"].groupby(["estimator", "seed"]).relrmse.median().unstack()
rB["median_relrmse_bern_by_estimator_and_draw"] = rk4.round(3).to_dict("index")
rB["rank_correlation_between_draws"] = {f"{a}-{b}": float(rk4[a].corr(rk4[b], method="spearman")) for a, b in itertools.combinations([1, 2, 3], 2)}
dr = x[(x.estimator == "OLS_lin_f") & x.nonlinear].groupby(["design", "seed"]).log_rmse_ratio.median().unstack()
rB["design_median_log_ratio_olslinf_nonlinear_by_draw"] = dr.round(3).to_dict("index")
dr.round(4).to_csv(os.path.join(OUT, "e12_design_ranking_by_draw.csv"))

save("c3c4_graph_draws.json", res)
for k, v in res.items():
    print(k)
    print(json.dumps({a: b for a, b in v.items() if a not in ("entries_differing", "h4_by_draw")}, indent=1, default=float)[:6000])
print(H.round(3).to_string())
print(len(rA["entries_differing"]), "entries differ")
for r in rA["entries_differing"][:20]:
    print(r)
