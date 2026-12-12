"""Summarise run_grid outputs into per-cell tables with two interval types:
  *_mc_*    split-to-split Monte-Carlo interval (replications of the random search/report split on a fixed pool);
  *_pool_*  pool-level interval: (synthetic arm, several pool seeds) across-seed t interval of the per-pool value, or
            (single pool, boot replications present) pool-bootstrap interval with the within-pool MC noise removed.
Usage: summarize.py OUTDIR PREFIX [PREFIX ...]   (PREFIX = path stem of <stem>_cells/_reps/_protocols.parquet; the
stem's name 'tag_tauX_sK' gives experiment tag, tau and pool seed when present).
Writes OUTDIR/<tag>_delta.csv and OUTDIR/<tag>_protocols.csv."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
out = sys.argv[1]; stems = sys.argv[2:]


from loadres import wilson, load, pool_level, pool_sd_ub, KEY



def _mean_intervals(mc, bt, col):
    """mean of `col` over the mc replications with its split-to-split interval (normal, over replications) and its pool-level interval
    (across pool seeds, or pool bootstrap with the within-pool noise removed), as (mean, mc_lo, mc_hi, pool_lo, pool_hi)."""
    v = mc[col].values; m = v.mean(); se = v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else np.nan
    seeds = [x[col].mean() for _, x in mc.groupby("pool_seed")]
    bb = bt.groupby("boot")[col].agg(["mean", "var", "count"]) if len(bt) else pd.DataFrame(columns=["mean", "var", "count"])
    noise = float((bb["var"] / bb["count"]).mean()) if len(bb) else 0.0
    lo, hi, _ = pool_level(seeds, bb["mean"].values, noise, m)
    return m, m - 1.96 * se, m + 1.96 * se, lo, hi


def _rmse_intervals(mc, bt):
    """rmse of the error with delta-method-free intervals: the two kinds of interval of the mean squared error, square-rooted."""
    sq = mc.assign(e2=mc.err ** 2); m, a, b, c, d = _mean_intervals(sq, bt.assign(e2=bt.err ** 2) if len(bt) else bt, "e2")
    f = lambda x: np.sqrt(max(x, 0)) if x == x else np.nan
    return f(m), f(a), f(b), f(c), f(d)

R, Pr = [], []
for s in stems:
    r, p = load(s); R.append(r); Pr.append(p) if p is not None else None
R = pd.concat(R, ignore_index=True); Pr = pd.concat(Pr, ignore_index=True) if Pr else None
rows = []
for key, g in R.groupby(KEY, dropna=False):
    mc = g[g.kind == "mc"]; bt = g[g.kind == "boot"]
    seeds = [x.delta.mean() for _, x in mc.groupby("pool_seed")]
    m = mc.delta.mean(); sd = mc.delta.std(); se = sd / np.sqrt(len(mc))
    lo, hi, psd = pool_level(seeds, bt.delta.values, bt.delta_var_within.mean() if len(bt) else 0, m)
    rows.append(dict(zip(KEY, key), n_pool_seeds=len(seeds), n_reps=len(mc), delta_mean=m, delta_split_sd=sd, delta_mc_lo=m - 1.96 * se,
                     delta_mc_hi=m + 1.96 * se, delta_pool_lo=lo, delta_pool_hi=hi, delta_pool_sd=psd,
                     delta_pool_sd_ub=pool_sd_ub(bt.delta.values, bt.delta_var_within.mean()) if len(bt) else np.nan,
                     reported=mc.reported.mean(), fresh=mc.fresh.mean(), K_eff=mc.K_eff.mean(), spread_noise=mc.sn.mean(), leak=mc.leak.mean()))
D = pd.DataFrame(rows)
for tag, g in D.groupby("tag"): g.to_csv(f"{out}/{tag}_delta.csv", index=False)

if Pr is not None:
    Pr["err"] = Pr.est - Pr.target; Pr["cover"] = ((Pr.lo <= Pr.target) & (Pr.target <= Pr.hi)).astype(float)
    Pr["width"] = Pr.hi - Pr.lo
    rows = []
    for key, g in Pr.groupby(KEY + ["protocol"], dropna=False):
        mc = g[g.kind == "mc"]
        k = mc.cover.sum(); nn = len(mc); c = k / nn; wl, wh = wilson(k, nn)
        seeds = [x.cover.mean() for _, x in mc.groupby("pool_seed")]
        bt = g[g.kind == "boot"]; bb = bt.groupby("boot").cover.agg(["mean", "count"]) if len(bt) else pd.DataFrame(columns=["mean", "count"])
        noise = float((bb["mean"] * (1 - bb["mean"]) / bb["count"]).mean()) if len(bb) else 0.0
        lo, hi, psd = pool_level(seeds, bb["mean"].values, noise, c)
        m1 = _mean_intervals(mc, bt, "err"); m2 = _mean_intervals(mc, bt, "target"); m3 = _mean_intervals(mc, bt, "est")
        rm = _rmse_intervals(mc, bt)
        rows.append(dict(zip(KEY + ["protocol"], key), n_reps=nn, coverage=c, cov_mc_lo=wl, cov_mc_hi=wh, cov_pool_lo=float(np.clip(lo, 0, 1)), cov_pool_hi=float(np.clip(hi, 0, 1)), cov_pool_sd_ub=pool_sd_ub(bb['mean'].values, noise) if len(bb) else np.nan,
                         bias=m1[0], bias_mc_lo=m1[1], bias_mc_hi=m1[2], bias_pool_lo=m1[3], bias_pool_hi=m1[4],
                         rmse=rm[0], rmse_mc_lo=rm[1], rmse_mc_hi=rm[2], rmse_pool_lo=rm[3], rmse_pool_hi=rm[4],
                         err_sd=mc.err.std(), width=mc.width.mean(),
                         fresh_delivered=m2[0], fresh_delivered_mc_lo=m2[1], fresh_delivered_mc_hi=m2[2], fresh_delivered_pool_lo=m2[3], fresh_delivered_pool_hi=m2[4],
                         est_mean=m3[0], est_mean_mc_lo=m3[1], est_mean_mc_hi=m3[2], est_mean_pool_lo=m3[3], est_mean_pool_hi=m3[4]))
    for tag, g in pd.DataFrame(rows).groupby("tag"): g.to_csv(f"{out}/{tag}_protocols.csv", index=False)
print("ok", len(D), "delta cells")
