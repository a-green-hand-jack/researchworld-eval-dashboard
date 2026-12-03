"""H2: bias floor of the linear fit under saturating spillover; calibration against the closed-form pooled-OLS prediction."""
from common import *
from gatesim import graphs, theory

d = load("e02")
d = d[d.estimator.isin(["OLS_lin_f", "OLS_lin_s"])].copy()
d["gid"] = d.graph_n.astype(str) + "|" + d.graph_d.astype(str)
deg_cache = {}


def degs(n, dd):
    if (n, dd) not in deg_cache:
        A, _ = graphs.make_graph("er", 1, n=int(n), d=dd)
        deg_cache[(n, dd)] = np.asarray(A.sum(1)).ravel().astype(int)
    return deg_cache[(n, dd)]


def predict(r):
    dg = degs(r.graph_n, r.graph_d)
    dg = dg[dg > 0]
    k, c = r.get("mech_kappa"), r.get("mech_count_scale")
    if r.mech_kind == "sat_frac":
        h = lambda f, dd: r.mech_gamma * np.tanh(k * f) / np.tanh(k)
    else:
        h = lambda f, dd: r.mech_gamma * np.tanh(f * dd / c)
    x = (lambda f, dd: f) if r.estimator == "OLS_lin_f" else (lambda f, dd: f * dd)
    p = theory.pooled_fit_prediction(dg, r.design_p, x, h)
    return pd.Series(dict(pred_bias=p["bias"], pred_bias1=p["bias1"], pred_bias0=p["bias0"]))


d = d.join(d.apply(predict, axis=1))
d["pm"] = d.mech_kappa.fillna(d.mech_count_scale)
d["dev"] = d.bias - d.pred_bias
d["within"] = d.dev.abs() <= 3 * d.bias_se + 0.01
out = {}
for est, g in d.groupby("estimator"):
    X = np.c_[np.ones(len(g)), g.pred_bias]
    b = np.linalg.lstsq(X, g.bias.values, rcond=None)[0]
    gids = g.gid.values; ug = np.unique(gids); rng = np.random.default_rng(2); bs = []
    for _ in range(1000):
        idx = np.concatenate([np.flatnonzero(gids == k) for k in rng.choice(ug, len(ug))])
        bs.append(np.linalg.lstsq(X[idx], g.bias.values[idx], rcond=None)[0][1])
    out[f"calib_{est}"] = dict(n_cells=len(g), slope=float(b[1]), intercept=float(b[0]), slope_ci=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                              share_within=float(g.within.mean()), median_abs_dev=float(g.dev.abs().median()),
                              by_mech=g.groupby("mech_kind").within.mean().to_dict())
    out[f"calib_{est}"]["verdict"] = ("supported" if out[f"calib_{est}"]["slope_ci"][0] >= .95 and out[f"calib_{est}"]["slope_ci"][1] <= 1.05
                                      and out[f"calib_{est}"]["share_within"] >= .9 else "not supported (see slope/share)")
# floor: bias and SD at the smallest vs largest n
key = ["estimator", "mech_kind", "pm", "graph_d", "design_p"]
lo = d[d.graph_n == 500].set_index(key); hi = d[d.graph_n == 16000].set_index(key)
j = lo[["bias", "sd", "pred_bias"]].join(hi[["bias", "sd", "pred_bias"]], lsuffix="_500", rsuffix="_16000")
j["bias_ratio"] = j.bias_16000.abs() / j.bias_500.abs()
j["sd_ratio"] = j.sd_500 / j.sd_16000
j = j.reset_index()
j["gid"] = j.graph_d.astype(str)
fl = {}
for est, g in j.groupby("estimator"):
    big = g[g.bias_500.abs() > 0.05]  # only cells where the bias is non-negligible
    fl[est] = dict(n_cells=len(big), median_bias_ratio=float(big.bias_ratio.median()),
                   ci=list(boot_ci(big.bias_ratio.values, big.gid.values)[1:]), median_sd_ratio=float(big.sd_ratio.median()), sqrt32=float(np.sqrt(32)),
                   share_bias_ratio_in_0p9_1p1=float(((big.bias_ratio > .9) & (big.bias_ratio < 1.1)).mean()))
for e, v in fl.items():
    v["verdict"] = "supported" if (0.9 <= v["median_bias_ratio"] <= 1.1 and abs(v["median_sd_ratio"] / v["sqrt32"] - 1) <= 0.15) else "not supported (see ratios)"
out["floor"] = fl
# count saturation: |bias| at d=32 vs d=4 (direction), same (n, p, c)
c = d[d.mech_kind == "sat_count"]
cs = {}
for est, g in c.groupby("estimator"):
    a = g[g.graph_d == 4].set_index(["graph_n", "design_p", "pm"]).bias.abs()
    b = g[g.graph_d == 32].set_index(["graph_n", "design_p", "pm"]).bias.abs()
    cs[est] = dict(n_cells=len(a), share_d32_gt_d4=float((b > a.reindex(b.index)).mean()))
    cs[est]["verdict"] = "supported" if cs[est]["share_d32_gt_d4"] >= .9 else "not supported"
out["count_saturation"] = cs
# bias vs n slope on log scale (OLS_lin_f, sat_frac, d>=8)
sl = {}
for est, g in d[d.mech_kind.isin(["sat_frac", "sat_count"])].groupby(["estimator", "mech_kind"]):
    g = g[g.bias.abs() > 0.05]
    X = np.c_[np.ones(len(g)), np.log(g.graph_n)]
    sl["|".join(g_ for g_ in g.estimator.iloc[:1].tolist() + [g.mech_kind.iloc[0]])] = float(np.linalg.lstsq(X, np.log(g.bias.abs().values), rcond=None)[0][1])
out["loglog_slope_absbias_on_n"] = sl
save("h2.json", out)
d.to_csv(os.path.join(OUT, "h2_cells.csv"), index=False)
print(json.dumps(out, indent=1, default=float)[:5000])
