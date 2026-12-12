"""C9/H5 meta-regression: does the counterfactual leverage L explain log SD beyond (log n, log mean degree, log sigma)?
Pool: Bernoulli cells with rho = 0 from E1, E2, E3, E4, E5 (OLS_lin_f with sc_L_lin_f, OLS_eng with sc_L_eng; SD of the estimate over replicates).
Leave-one-graph-out (graph configuration = gid) R^2; coefficient of log L with a percentile bootstrap over graph configurations.
Verdict rule (PREREG H5): R^2 gain >= 0.05 and coefficient interval contains 0.5."""
from common import *

rng = np.random.default_rng(0)
frames = []
for e in ("e01", "e02", "e03", "e04", "e05"):
    d = load(e)
    d["exp"] = e
    d = add_gid(d)
    frames.append(d[(d.design_type == "bern") & (d.rho == 0) & d.estimator.isin(["OLS_lin_f", "OLS_eng"]) & d.sd.notna() & (d.sd > 0)])
D = pd.concat(frames, ignore_index=True)
D["sa"] = D.mech_sa.fillna(0.0)
D["sig_eff"] = np.sqrt(D.sigma ** 2 + D.sa ** 2)


def design_matrix(d, cols):
    return np.column_stack([np.ones(len(d))] + [d[c].values for c in cols])


def logo(d, cols, y="lsd"):
    X, t = design_matrix(d, cols), d[y].values
    pred = np.empty(len(d))
    for g, idx in d.groupby("gid").indices.items():
        m = np.ones(len(d), bool); m[idx] = False
        b = np.linalg.lstsq(X[m], t[m], rcond=None)[0]
        pred[idx] = X[idx] @ b
    return (t - pred) ** 2


def analyse(d, Lcol, tag, base_extra=()):
    d = d.copy()
    d["lsd"] = np.log(d.sd); d["ln"] = np.log(d.n); d["ld"] = np.log(d.g_mean_deg); d["ls"] = np.log(d.sigma)
    d["lse"] = np.log(d.sig_eff); d["lp"] = np.log(d.design_p * (1 - d.design_p)); d["lL"] = np.log(d[Lcol])
    base = ["ln", "ld", "ls"] + list(base_extra)
    aug = base + ["lL"]
    sst = ((d.lsd - d.lsd.mean()) ** 2).sum()
    e0, e1 = logo(d, base), logo(d, aug)
    r2b, r2a = 1 - e0.sum() / sst, 1 - e1.sum() / sst
    # bootstrap over graph configurations: gain in LOGO R^2 and coefficient of log L
    groups = d.gid.values
    idx = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    gains, coefs = [], []
    X = design_matrix(d, aug); t = d.lsd.values
    for _ in range(500):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))])
        gains.append((e0[pick].sum() - e1[pick].sum()) / ((t[pick] - t[pick].mean()) ** 2).sum())
        coefs.append(np.linalg.lstsq(X[pick], t[pick], rcond=None)[0][-1])
    b = np.linalg.lstsq(X, t, rcond=None)[0]
    res = dict(n_cells=len(d), n_graph_configs=len(idx), r2_logo_base=float(r2b), r2_logo_with_logL=float(r2a), gain=float(r2a - r2b),
               gain_ci=[float(np.quantile(gains, .025)), float(np.quantile(gains, .975))], coef_logL=float(b[-1]),
               coef_ci=[float(np.quantile(coefs, .025)), float(np.quantile(coefs, .975))], coefs=dict(zip(["const"] + aug, map(float, b))))
    gain_ok, coef_ok = res["gain"] >= .05, res["coef_ci"][0] <= .5 <= res["coef_ci"][1]
    res["criteria"] = dict(gain_ge_0p05=bool(gain_ok), coef_ci_contains_0p5=bool(coef_ok), baseline_leaves_room=bool(r2b < .95))
    res["verdict"] = "supported" if gain_ok and coef_ok else (
        "not supported" if (res["gain_ci"][1] < .05 or res["coef_ci"][1] < .5 or res["coef_ci"][0] > .5) else "undecided")
    return res


out = {}
for est, Lcol in (("OLS_lin_f", "sc_L_lin_f"), ("OLS_eng", "sc_L_eng")):
    d = D[D.estimator == est]
    d = d[d[Lcol] > 0]
    out[f"{est}|prereg_spec"] = analyse(d, Lcol, est)
    out[f"{est}|plus_log_p(1-p)"] = analyse(d, Lcol, est, base_extra=("lp",))
    # robustness: only the E1 grid (the sampling-law design, one mechanism), and only the synthetic graphs of E3
    if (d.exp == "e01").any():
        out[f"{est}|E1_only"] = analyse(d[d.exp == "e01"], Lcol, est, base_extra=("lp",))
    out[f"{est}|no_E1"] = analyse(d[d.exp != "e01"], Lcol, est, base_extra=("lp",))
save("c9_meta.json", out)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "coefs"} for k, v in out.items()}, indent=1, default=float))
