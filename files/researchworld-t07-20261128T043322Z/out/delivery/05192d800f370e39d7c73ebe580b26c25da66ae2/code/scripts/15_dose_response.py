"""C3 dose-response: does the per-model gain of a method over the random mean depend on how far the target is from the sources?
usage: 15_dose_response.py <per_model.parquet> <out csv> [B]
gain = log(rmse_over_draws[method] / rmse_over_draws[srs|mean]) for the same (bench, regime, split, model, n); negative = better than random.
x in {shift_dist (distance to nearest source in the item-accuracy profile), above_src_max (target score minus best source score)}.
Per (bench, regime, method, n, x): Spearman(gain, x) over target-model rows, 95% CI from a bootstrap resampling model families
(a model with no family is its own cluster). Row bench == 'ALL': mean of the per-benchmark Spearman, CI from a bootstrap over benchmarks.
Oracles are kept with is_oracle=1."""
import sys, numpy as np, pandas as pd
from scipy.stats import spearmanr
B = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
rng = np.random.default_rng(0)
pm = pd.read_parquet(sys.argv[1])
base = pm[pm.method == "srs|mean"].set_index(["bench", "regime", "split_id", "model", "n"]).rmse_over_draws.rename("base")
pm = pm[pm.method != "srs|mean"].join(base, on=["bench", "regime", "split_id", "model", "n"], how="inner")
pm["gain"] = np.log(pm.rmse_over_draws / pm.base)
pm = pm[np.isfinite(pm.gain)]
pm["cluster"] = np.where(pm.family.fillna("") == "", pm.model, pm.family)
XS = ["shift_dist", "above_src_max"]


def rho(a, b):
    if len(a) < 5 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return np.nan
    return spearmanr(a, b)[0]


def cboot(g, x):
    cl = g.cluster.values
    u, inv = np.unique(cl, return_inverse=True)
    idx = [np.where(inv == k)[0] for k in range(len(u))]
    if len(u) < 3:
        return np.nan, np.nan
    xv, yv = g[x].values, g.gain.values
    r = []
    for _ in range(B):
        pick = rng.integers(0, len(u), len(u))
        ii = np.concatenate([idx[k] for k in pick])
        r.append(rho(xv[ii], yv[ii]))
    r = np.array(r)
    return tuple(np.nanpercentile(r, [2.5, 97.5])) if np.isfinite(r).sum() > 20 else (np.nan, np.nan)


rows = []
for (bench, regime, method, n), g in pm.groupby(["bench", "regime", "method", "n"]):
    for x in XS:
        lo, hi = cboot(g, x)
        rows.append(dict(bench=bench, regime=regime, method=method, n=n, x=x, rho=rho(g[x].values, g.gain.values), ci_lo=lo, ci_hi=hi,
                         n_rows=len(g), n_clusters=g.cluster.nunique(), is_oracle=int(method.split("|")[1].startswith("oracle"))))
d = pd.DataFrame(rows)
al = []
for (regime, method, n, x), g in d.dropna(subset=["rho"]).groupby(["regime", "method", "n", "x"]):
    r = g.rho.values
    bs = np.array([r[rng.integers(0, len(r), len(r))].mean() for _ in range(B)])
    al.append(dict(bench="ALL", regime=regime, method=method, n=n, x=x, rho=r.mean(), ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5),
                   n_rows=int(g.n_rows.sum()), n_clusters=int(g.n_clusters.sum()), k_bench=len(r), is_oracle=int(g.is_oracle.iloc[0])))
d = pd.concat([d, pd.DataFrame(al)], ignore_index=True)
d["B"] = B
d.to_csv(sys.argv[2], index=False)
print(len(d), "rows")
