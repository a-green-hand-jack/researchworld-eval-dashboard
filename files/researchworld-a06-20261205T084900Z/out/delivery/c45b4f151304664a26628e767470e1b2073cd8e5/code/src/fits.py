"""E2: slope of log(Delta) on log(n) per (generator, procedure, K[, tau]) with both interval types.
Slope = OLS slope of log of the cell-mean Delta on log n, over every n with a positive mean Delta (fewer than 3 such n: no fit).
  slope_mc_*   : bootstrap (B=400) of the replications within each n cell (pool fixed; pool seeds pooled);
  slope_pool_* : (several pool seeds) t interval of the per-pool slopes; (single pool with boot rows) the unpaired pool-bootstrap
                 variance of the slope with the within-pool noise removed (unpaired = each n cell has its own pool draws, so it
                 over-states between-pool variance of a pool-wide shift); NaN if the between-pool variance is not distinguishable
                 from the replication noise, then slope_pool_sd_ub gives a chi-square upper bound on the sd.
Usage: fits.py OUTFILE.csv STEM [STEM ...]   (stems as for summarize.py)"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.stats import t as tdist, chi2
from loadres import load

out = sys.argv[1]; stems = sys.argv[2:]
R = pd.concat([load(s)[0] for s in stems], ignore_index=True)
G = ["tag", "tau", "gen", "proc", "params", "K"]
rng = np.random.default_rng(0)


def slope(ns, ms):
    x = np.log(ns); y = np.log(ms); xc = x - x.mean()
    w = xc / (xc ** 2).sum()
    b = float(w @ y); a = y.mean() - b * x.mean()
    ss = ((y - a - b * x) ** 2).sum(); st = ((y - y.mean()) ** 2).sum()
    return b, w, (1 - ss / st if st > 0 else np.nan)


rows = []
for key, g in R.groupby(G, dropna=False):
    mc = g[g.kind == "mc"]; bt = g[g.kind == "boot"]
    cell = mc.groupby("n").delta.mean()
    ns = np.array([n for n in cell.index if cell[n] > 0]); 
    if len(ns) < 3: continue
    ms = np.array([cell[n] for n in ns]); b, w, r2 = slope(ns, ms)
    arrs = {n: mc[mc.n == n].delta.values for n in ns}
    lo_ok = bool(all(a.mean() - 1.96 * a.std(ddof=1) / np.sqrt(len(a)) > 0 for a in arrs.values()))   # Delta > 0 resolved at every n
    bs = [slope(ns, np.array([rng.choice(arrs[n], len(arrs[n])).mean() for n in ns]))[0] for _ in range(400)]
    bs = np.array([v for v in bs if np.isfinite(v)])
    r = dict(zip(G, key), n_min=int(ns.min()), n_max=int(ns.max()), n_points=len(ns), slope=b, r2=r2,
             slope_mc_lo=np.percentile(bs, 2.5), slope_mc_hi=np.percentile(bs, 97.5), pool_kind="none", delta_positive_at_every_n=lo_ok,
             slope_pool_lo=np.nan, slope_pool_hi=np.nan, slope_pool_sd=np.nan, slope_pool_sd_ub=np.nan, mean_delta_at_nmin=ms[0], mean_delta_at_nmax=ms[-1])
    seeds = sorted(mc.pool_seed.unique())
    if len(seeds) > 1:
        sl = []
        for s in seeds:
            c = mc[mc.pool_seed == s].groupby("n").delta.mean()
            if all(c.get(n, -1) > 0 for n in ns): sl.append(slope(ns, np.array([c[n] for n in ns]))[0])
        if len(sl) > 1:
            sd = np.std(sl, ddof=1); h = tdist.ppf(0.975, len(sl) - 1) * sd / np.sqrt(len(sl))
            r.update(pool_kind=f"across_{len(sl)}_pool_seeds_t", slope_pool_lo=b - h, slope_pool_hi=b + h, slope_pool_sd=sd)
    elif len(bt):
        sb = []; noise = 0.0; B = None
        per = {n: bt[bt.n == n].sort_values("rep") for n in ns}
        paired = "paired" in bt and bool(bt.paired.fillna(False).astype(bool).all())
        B = min(len(per[n]) for n in ns)
        if B > 3:
            Y = np.array([per[n].delta.values[:B] for n in ns])          # (n, B): column j = bootstrap pool j; paired across n only if the same weights were used in every cell (paired flag)
            sb = np.array([slope(ns, np.maximum(Y[:, j], 1e-9))[0] for j in range(B)])
            noise = float(sum(w[i] ** 2 * per[n].delta_var_within.mean() / ms[i] ** 2 for i, n in enumerate(ns)))
            v = np.var(sb, ddof=1) - noise
            r["slope_pool_sd_ub"] = float(np.sqrt(max(0.0, (B - 1) * np.var(sb, ddof=1) / chi2.ppf(0.05, B - 1) - noise)))
            r["pool_kind"] = f"pool_bootstrap_B{B}_" + ("paired" if paired else "unpaired")
            if v > 0: r.update(slope_pool_lo=b - 1.96 * np.sqrt(v), slope_pool_hi=b + 1.96 * np.sqrt(v), slope_pool_sd=np.sqrt(v))
    rows.append(r)
pd.DataFrame(rows).to_csv(out, index=False)
print("fits", len(rows))
