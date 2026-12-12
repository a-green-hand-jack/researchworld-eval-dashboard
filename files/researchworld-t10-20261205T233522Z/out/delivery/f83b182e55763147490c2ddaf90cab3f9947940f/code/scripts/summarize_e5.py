"""E5 summary (DESIGN v2.1-B).  Reads results/e5_crossover.csv (+ e5_predictions.csv, e5_pred_curves.csv); writes
results/e5_nstar.csv (one row per estimator x a x d x r): measured crossover with 95% interval, closed-form n*, confirmation,
and results/e5_curve_check.csv (measured vs predicted MSE ratio per cell).
Measured crossover: the n where the decreasing isotonic (weights 1/se^2) fit of the paired MSE ratio estimator/PPI++ crosses 1,
log-linear between adjacent grid points; censored if the fit is <1 at the smallest or >1 at the largest n.  95% interval:
B=2000 parametric resamples of the cell ratios from N(ratio, se^2) (cells are independent Monte Carlo runs with their own
seeds; source of randomness: the Monte Carlo repetitions), refit and recross; the percentile interval is reported with the share
of resamples that are censored.  Confirmed iff n*_meas lies in [n*_pred/2, 2 n*_pred]; failed iff the 95% interval is entirely
outside; else inconclusive.  Usage: python3 scripts/summarize_e5.py"""
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression

rng = np.random.default_rng(20261207)
B = 2000


def crossing(n, ratio, w):
    f = IsotonicRegression(increasing=False).fit(np.log(n), ratio, sample_weight=w).predict(np.log(n))
    if f[0] < 1: return -1.0       # below 1 already at the smallest n: censored low
    if f[-1] > 1: return np.inf    # above 1 at the largest n: censored high
    i = np.where((f[:-1] >= 1) & (f[1:] < 1))[0][-1]
    if f[i] == f[i + 1]: return float(n[i])
    t = (f[i] - 1) / (f[i] - f[i + 1])
    return float(np.exp(np.log(n[i]) + t * (np.log(n[i + 1]) - np.log(n[i]))))


res = pd.read_csv("results/e5_crossover.csv")
pred = pd.read_csv("results/e5_predictions.csv")
curve = pd.read_csv("results/e5_pred_curves.csv")
res["est"] = res.method.str.extract(r"^(pool|ins)_d")[0].map({"pool": "crossfit", "ins": "insample"})
res["d"] = res.method.str.extract(r"_d(\d+)$")[0].astype(float)
x = res.dropna(subset=["est", "d"]).copy(); x["d"] = x.d.astype(int)
out, chk = [], []
for (est, a, d, r), g in x.groupby(["est", "a", "d", "r"]):
    g = g.sort_values("n"); n = g.n.to_numpy(float); rat = g.mse_ratio_vs_ppipp.to_numpy(); se = np.maximum(g.mse_ratio_se.to_numpy(), 1e-9)
    p = pred[(pred.a == a) & (pred.d == d) & (pred.r == r)].iloc[0]
    ns_pred = p["nstar_" + est]; prim = int(p["primary_" + est])
    if len(n) < 4: continue
    c0 = crossing(n, rat, 1 / se**2)
    bs = np.array([crossing(n, rat + se * rng.standard_normal(len(n)), 1 / se**2) for _ in range(B)])
    fin = bs[np.isfinite(bs) & (bs > 0)]
    cens = "low" if c0 < 0 else ("high" if np.isinf(c0) else "no")
    lo, hi = (np.percentile(fin, [2.5, 97.5]) if len(fin) > 0.5 * B else (np.nan, np.nan))
    status = "censored" if cens != "no" else ("confirmed" if ns_pred / 2 <= c0 <= 2 * ns_pred else
             ("failed" if (hi < ns_pred / 2 or lo > 2 * ns_pred) else "inconclusive"))
    out.append(dict(estimator=est, a=a, d=d, q=d, r=r, K=5, nstar_measured=(c0 if cens == "no" else np.nan), ci_lo=lo, ci_hi=hi,
                    censored=cens, share_resamples_censored=1 - len(fin) / B, nstar_formula=ns_pred, primary=prim, status=status,
                    ratio_at_nmin=rat[0], ratio_at_nmax=rat[-1], n_cells=len(n)))
    cc = curve[(curve.a == a) & (curve.d == d) & (curve.r == r) & (curve.estimator == est)].set_index("n")
    for ni, ri, si in zip(n, rat, se):
        if ni in cc.index:
            chk.append(dict(estimator=est, a=a, d=d, r=r, n=int(ni), ratio_meas=ri, ratio_se=si, ratio_pred=cc.loc[ni, "ratio_mse_pred"],
                            z=(ri - cc.loc[ni, "ratio_mse_pred"]) / si, primary=prim))
o = pd.DataFrame(out); o.to_csv("results/e5_nstar.csv", index=False)
c = pd.DataFrame(chk); c.to_csv("results/e5_curve_check.csv", index=False)
pr = o[o.primary == 1]
print(pr.groupby(["estimator", "status"]).size().unstack(fill_value=0))
print("descriptive:", o[o.primary == 0].groupby(["estimator", "status"]).size().unstack(fill_value=0).to_dict())
