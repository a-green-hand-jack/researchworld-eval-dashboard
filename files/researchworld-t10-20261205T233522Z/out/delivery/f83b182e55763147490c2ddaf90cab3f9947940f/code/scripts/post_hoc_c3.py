"""Post hoc (labeled so): C3 'regular cells' for E4 -- does a criterion built from pre-run, label-free quantities separate the cells where the
width formula predicts the measured gain from those where it does not?  Reads results/e4_spectrum.csv, results/e4_predictions.csv (committed
before the E4 run, commit 95ce531) and the pool files data/e4/pools/*.npz (f only).
Pre-run quantities per (predictor, cell, learner): cost_pre = q_eff * kappa(r) / n, kappa(r) = r(1+r/phi)/(1+r)^2 (r=N/n, phi=0.8): the first-order
cost of learning of the pooled cross-fitted estimator in units of sigma^2/n (q_eff: pool sandwich constant of the learner, e4_predictions.csv);
kurt_f = excess kurtosis of the pool's f (heavy-tail measure; the constructed predictors exp/cube make it large).
q_cols = number of basis columns of the learner including the intercept (spline 7; add 7 + the non-constant X columns of the pool), qn = q_cols/n.
Criterion A (primary; the learning-cost form of the Brief's 'q/n >~ 6%, or a heavy-tailed predictor'):  regular  <=>  cost_pre <= 0.03 and kurt_f < 10.
Criterion B (the Brief's literal form):  regular_qn  <=>  q_cols/n < 0.06 and kurt_f < 10.  B is enough for the spline but not for the additive learner,
whose pool-sandwich constant q_eff is far above its column count on pools with heavy-tailed X (A uses q_eff).  The thresholds (0.03, 0.06, 10) were chosen
AFTER the E4 outcomes were seen, so the grid of (cost_pre, kurt_f) thresholds is reported beside the choice.
No outcome (coverage validity, measured ratio) enters the criterion; coverage validity is not used to select cells.
Agreement per set: median absolute log error of the measured width ratio against the learned-estimator prediction (and the oracle formula), slope and
intercept of log(measured) on log(prediction), the share of cells within 2% of the prediction; interval = cluster bootstrap over pools (6 pools: the
cluster is the pool because the predictors of one pool share its rows; 6 clusters is few, so these are coarse), B=2000.
Outputs: results/e4_regular_cells.csv (per cell: features, flag, errors), results/e4_regular_summary.csv, results/e4_regular_grid.csv.
Usage: python3 -I scripts/post_hoc_c3.py   (run from the repo root)"""
import numpy as np, pandas as pd
from scipy import stats

PHI = 0.8; COST_TH, QN_TH, KURT_TH = 0.03, 0.06, 10.0
rng = np.random.default_rng(20261211)
s = pd.read_csv("results/e4_spectrum.csv"); s = s[s.kind != "control_affine"]
pr = pd.read_csv("results/e4_predictions.csv")[["name", "n", "N", "learner", "q_eff"]]
s = s.merge(pr, on=["name", "n", "N", "learner"], how="inner")
s = s[s.learner.isin(["spline", "add"]) & s.ratio_predicted_learned.notna()].copy()
kurt, px = {}, {}
for nm in s.name.unique():
    d = np.load(f"data/e4/pools/{nm}.npz"); f = d["f"].astype(float); kurt[nm] = stats.kurtosis((f - f.mean()) / f.std())
    px[nm] = int((d["X"].std(0) > 0).sum())
s["kurt_f"] = s.name.map(kurt); r = s.N / s.n
s["q_cols"] = np.where(s.learner == "add", 7 + s.name.map(px), 7); s["qn"] = s.q_cols / s.n
s["cost_pre"] = s.q_eff * r * (1 + r / PHI) / (1 + r) ** 2 / s.n
s["err_learned"] = np.log(s.ratio_measured / s.ratio_predicted_learned); s["err_oracle"] = np.log(s.ratio_measured / s.ratio_predicted_oracle)
s["regular"] = ((s.cost_pre <= COST_TH) & (s.kurt_f < KURT_TH)).astype(int)
s["regular_qn"] = ((s.qn < QN_TH) & (s.kurt_f < KURT_TH)).astype(int)
s["n_ge_300"] = (s.n >= 300).astype(int)


def agree(g):
    if len(g) < 3: return dict(n_cells=len(g))
    x, y, xo = np.log(g.ratio_predicted_learned.values), np.log(g.ratio_measured.values), np.log(g.ratio_predicted_oracle.values)
    d = dict(n_cells=len(g), n_predictors=g.name.nunique(), n_pools=g.pool.nunique(),
             mae_log_learned=np.median(np.abs(g.err_learned)), mae_log_oracle=np.median(np.abs(g.err_oracle)),
             share_within_2pct_learned=np.mean(np.abs(g.err_learned) < 0.02), max_abs_log_err_learned=np.abs(g.err_learned).max())
    d["slope_learned"], d["icpt_learned"] = np.polyfit(x, y, 1) if x.std() > 1e-9 else (np.nan, np.nan)
    d["slope_oracle"], d["icpt_oracle"] = np.polyfit(xo, y, 1) if xo.std() > 1e-9 else (np.nan, np.nan)
    return d


def boot(g):
    d = agree(g); pools = g.pool.unique(); idx = {p: np.where(g.pool.values == p)[0] for p in pools}; acc = {k: [] for k in
        ("mae_log_learned", "mae_log_oracle", "slope_learned", "icpt_learned", "slope_oracle")}
    for _ in range(2000):
        ii = np.concatenate([idx[p] for p in rng.choice(pools, len(pools))]); b = agree(g.iloc[ii])
        for k in acc: acc[k].append(b.get(k, np.nan))
    for k, v in acc.items(): d[k + "_lo"], d[k + "_hi"] = np.nanpercentile(v, [2.5, 97.5])
    return d


out = []
for L, gl in s.groupby("learner"):
    for setname, g in (("all cells", gl), ("n>=300", gl[gl.n >= 300]), ("primary cell", gl[gl.primary == 1])):
        for crit, col in (("A cost_pre", "regular"), ("B q/n", "regular_qn")):
            for flag, nm in ((1, "regular"), (0, "irregular"), (None, "all")):
                h = g if flag is None else g[g[col] == flag]
                if len(h) >= 3: out.append(dict(learner=L, cells=setname, criterion=crit, class_=nm, **boot(h)))
            hv = g[(g[col] == 1) & (g.width_claim_ok == 1)]
            if len(hv) >= 3: out.append(dict(learner=L, cells=setname, criterion=crit, class_="regular & valid both arms", **boot(hv)))
o = pd.DataFrame(out).rename(columns={"class_": "class"}); o.to_csv("results/e4_regular_summary.csv", index=False)
s.drop(columns=["n_ge_300"]).to_csv("results/e4_regular_cells.csv", index=False)
grid = []
for ct in (0.02, 0.03, 0.04, 0.06, 0.1, 1.0):
    for kt in (5, 10, 30, 1e9):
        for L, gl in s.groupby("learner"):
            g = gl[(gl.cost_pre <= ct) & (gl.kurt_f <= kt)]; bad = gl.drop(g.index)
            grid.append(dict(learner=L, cost_th=ct, kurt_th=kt, n_regular=len(g), mae_log_learned_regular=np.median(np.abs(g.err_learned)) if len(g) else np.nan,
                             max_abs_log_err_regular=np.abs(g.err_learned).max() if len(g) else np.nan,
                             n_irregular=len(bad), mae_log_learned_irregular=np.median(np.abs(bad.err_learned)) if len(bad) else np.nan,
                             share_irregular_within_2pct=np.mean(np.abs(bad.err_learned) < 0.02) if len(bad) else np.nan))
pd.DataFrame(grid).to_csv("results/e4_regular_grid.csv", index=False)
pd.set_option("display.width", 250)
print(o[["learner", "cells", "criterion", "class", "n_cells", "n_pools", "mae_log_learned", "mae_log_oracle", "share_within_2pct_learned", "max_abs_log_err_learned",
         "slope_learned", "slope_learned_lo", "slope_learned_hi", "icpt_learned"]].round(4).to_string())
print(s[s.regular == 1].sort_values("err_learned", key=abs, ascending=False)[["name", "learner", "n", "N", "cost_pre", "kurt_f", "ratio_measured", "ratio_predicted_learned", "err_learned", "valid", "valid_ppipp"]].head(8).round(3).to_string())
