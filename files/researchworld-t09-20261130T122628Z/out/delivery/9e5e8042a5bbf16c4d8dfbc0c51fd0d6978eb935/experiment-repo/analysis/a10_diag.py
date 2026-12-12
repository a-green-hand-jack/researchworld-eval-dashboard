"""H8 diagnostic: can a design-only score or a data-driven score flag when the regression estimate is unreliable?
Uses E3, E4, E5 (cell table + stored per-replicate estimates). Target estimator OLS_lin_f (Chin-linear).
S_design = (log sqrt(L/n), mean of the all-treated / all-control extrapolation distances): computed from graph, design and exposure features only.
S_data  = (log mean over replicates of the spread max-min of tau_hat over {OLS_lin_f, OLS_eng, Ridge_eng}, log mean HC standard error of OLS_lin_f).
Across cells: leave-one-mechanism-family-out held-out error of log RMSE, baseline = (log n, log mean degree, log sigma, gamma, design type, clustering);
paired gain in squared error with a percentile bootstrap over graph configurations. Within cells: Spearman(score_r, |tau_hat_r - tau|) over replicates."""
from common import *
from scipy.stats import spearmanr

rng = np.random.default_rng(1)
CLS = ["OLS_lin_f", "OLS_eng", "Ridge_eng"]
rows, within = [], []
for e in ("e03", "e04", "e05"):
    d = add_gid(load(e)); d["exp"] = e
    raw = load_raw(e)
    t = d[d.estimator == "OLS_lin_f"].copy()
    sp, se, rho_sp, rho_se, rho_dm = [], [], [], [], []
    for _, r in t.iterrows():
        c = int(r["cell"])
        taus = np.vstack([raw[f"{c}|{k}|tau"] for k in CLS]).astype(float)
        spread = taus.max(0) - taus.min(0)
        err = np.abs(raw[f"{c}|OLS_lin_f|tau"].astype(float) - r.tau_true)
        sh = raw[f"{c}|OLS_lin_f|se_hc"].astype(float)
        ok = np.isfinite(spread) & np.isfinite(err) & np.isfinite(sh)
        sp.append(np.mean(spread[ok])); se.append(np.mean(sh[ok]))
        rho_sp.append(spearmanr(spread[ok], err[ok])[0] if ok.sum() > 10 else np.nan)
        rho_se.append(spearmanr(sh[ok], err[ok])[0] if ok.sum() > 10 else np.nan)
    t["spread"], t["se_hc_mean"], t["rho_spread"], t["rho_se"] = sp, se, rho_sp, rho_se
    rows.append(t)
T = pd.concat(rows, ignore_index=True)
T = T[T.rmse.notna() & (T.rmse > 0) & (T.spread > 0)].copy()
T["fam"] = T.mech_kind.astype(str)
T["y"] = np.log(T.rmse)
T["ln"], T["ld"], T["ls"] = np.log(T.n), np.log(T.g_mean_deg), np.log(T.sigma)
T["gam"] = T.mech_gamma.fillna(0.0)
for k in ("gcr", "sat"):
    T["d_" + k] = (T.design_type == k).astype(float)
for k in ("louvain", "lpa", "random", "planted"):
    T["c_" + k] = (T.design_clustering.astype(str) == k).astype(float)
T["x_lev"] = 0.5 * np.log(T.sc_L_lin_f / T.n)
T["x_ext"] = 0.5 * (T.sc_ext1 + T.sc_ext0)
T["x_spread"] = np.log(T.spread)
T["x_se"] = np.log(T.se_hc_mean)
base = ["ln", "ld", "ls", "gam", "d_gcr", "d_sat", "c_louvain", "c_lpa", "c_random", "c_planted"]
sets = {"baseline": base, "S_design": base + ["x_lev", "x_ext"], "S_data_spread": base + ["x_spread"], "S_data_se": base + ["x_se"],
        "S_design+S_data": base + ["x_lev", "x_ext", "x_spread"]}


def lomfo(cols):
    X = np.column_stack([np.ones(len(T))] + [T[c].values for c in cols]); y = T.y.values
    pred = np.empty(len(T))
    for f in T.fam.unique():
        te = (T.fam == f).values
        b = np.linalg.lstsq(X[~te], y[~te], rcond=1e-8)[0]
        pred[te] = X[te] @ b
    return (y - pred) ** 2


err = {k: lomfo(v) for k, v in sets.items()}
sst = ((T.y - T.y.mean()) ** 2).sum()
out = dict(n_cells=len(T), families=sorted(T.fam.unique().tolist()), heldout_R2={k: float(1 - v.sum() / sst) for k, v in err.items()})
groups = T.gid.values
gl = [np.flatnonzero(groups == g) for g in np.unique(groups)]
out["gain_in_squared_error"] = {}
for k in sets:
    if k == "baseline":
        continue
    diff = err["baseline"] - err[k]
    bs = [diff[np.concatenate([gl[i] for i in rng.integers(0, len(gl), len(gl))])].mean() for _ in range(1000)]
    out["gain_in_squared_error"][k] = dict(mean_gain=float(diff.mean()), ci=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                                           useful=bool(np.quantile(bs, .025) > 0))
# per family: baseline vs design-only vs data-driven held-out MSE
out["by_family_mse"] = {f: {k: float(err[k][(T.fam == f).values].mean()) for k in sets} for f in sorted(T.fam.unique())}
# within-cell
w = {}
for k in ("rho_spread", "rho_se"):
    v = T[k].values; m = np.isfinite(v)
    med, lo, hi = boot_ci(v[m], groups[m], np.nanmedian, B=1000)
    w[k] = dict(median=med, ci=[lo, hi], n_cells=int(m.sum()), share_positive=float((v[m] > 0).mean()))
bb = T.bias.abs() / T.sd
for lab, sel in (("bias_dominated(|bias|>sd)", bb > 1), ("noise_dominated", bb <= 1)):
    v = T.rho_spread[sel].values; g = groups[sel.values]; m = np.isfinite(v)
    if m.sum() > 5:
        med, lo, hi = boot_ci(v[m], g[m], np.nanmedian, B=1000)
        w["spread|" + lab] = dict(median=med, ci=[lo, hi], n_cells=int(m.sum()))
out["within_cell_spearman_with_abs_error"] = w
# cross-cell Spearman of each score with log RMSE and with log|bias|/sd
out["cross_cell_spearman_with_logrmse"] = {c: float(spearmanr(T[c], T.y)[0]) for c in ("x_lev", "x_ext", "x_spread", "x_se")}
out["cross_cell_spearman_with_bias_over_sd"] = {c: float(spearmanr(T[c], bb)[0]) for c in ("x_lev", "x_ext", "x_spread", "x_se")}
save("c9_diagnostic.json", out)
T[["exp", "cell", "gid", "fam", "design_type", "design_clustering", "n", "sigma", "rmse", "bias", "sd", "x_lev", "x_ext", "x_spread", "x_se",
   "rho_spread", "rho_se"]].to_csv(os.path.join(OUT, "c9_diagnostic_cells.csv"), index=False)
print(json.dumps(out, indent=1, default=float))
