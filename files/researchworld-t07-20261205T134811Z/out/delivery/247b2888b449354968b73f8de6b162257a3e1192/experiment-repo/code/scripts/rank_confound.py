"""Brief rev 14 (idea-repo#... experiment-repo#8): are the 13 fitted worlds' effective rank, item count N, mean accuracy, difficulty spread and number of source models confounded, and does the
correlation of the predictor effect with effective rank survive controlling for N and mean accuracy? No new run: from results/synthetic_fitted_effects.csv, synthetic_fitted.csv (N) and diagnostics.csv
(number of source models of the real benchmark, `n_sources_main`; the fitted worlds all simulate 100 sources, so this is a property of the real matrix, not of the world).
  python code/scripts/rank_confound.py [--results results] [--B 2000]  -> results/synthetic_fitted_rank_confound.csv, results/synthetic_fitted_rank_partial.csv
Table 1 (confound): Spearman of effective rank (fitted world, `eff_rank`) with N, mean target accuracy of the fitted world at that shift, difficulty spread, number of real source models; per shift; interval = percentile
bootstrap over the 13 worlds. Table 2 (partial): per predictor x shift x budget x design cell (the 12 cells of synthetic_fitted_rank_corr.csv per predictor): Spearman of the predictor effect (log MAE ratio, p-IRT vs plain mean of
the same design) with eff_rank, and the partial Spearman given (rank N, rank mean accuracy), and given (rank N, rank mean accuracy, rank difficulty spread): ranks, then residuals of each of the two ranked variables on the ranked controls
(OLS), then Pearson correlation of residuals; bootstrap over worlds (resampling worlds, recomputing everything)."""
import argparse
import numpy as np, pandas as pd
from scipy import stats

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); ap.add_argument("--B", type=int, default=2000); a = ap.parse_args()
R = a.results
eff = pd.read_csv(f"{R}/synthetic_fitted_effects.csv")
N = pd.read_csv(f"{R}/synthetic_fitted.csv").groupby("benchmark").N.first().rename("N")
ns = pd.read_csv(f"{R}/diagnostics.csv").drop_duplicates("benchmark").set_index("benchmark").n_sources_main.rename("n_sources_real")
eff = eff.join(N, on="benchmark").join(ns, on="benchmark")
assert eff.N.notna().all() and eff.n_sources_real.notna().all()
rng = np.random.default_rng(14)


def rk(x): return stats.rankdata(x)


def partial(x, y, Z):
    if Z.shape[1] == 0:
        return float(np.corrcoef(rk(x), rk(y))[0, 1])
    A = np.column_stack([np.ones(len(x))] + [rk(z) for z in Z.T])
    rx = rk(x) - A @ np.linalg.lstsq(A, rk(x), rcond=None)[0]; ry = rk(y) - A @ np.linalg.lstsq(A, rk(y), rcond=None)[0]
    return float(np.corrcoef(rx, ry)[0, 1])


def boot(fn, k):
    vals = []
    for _ in range(a.B):
        i = rng.integers(0, k, k)
        try:
            with np.errstate(all="ignore"):
                v = fn(i)
        except Exception:
            continue
        if np.isfinite(v): vals.append(v)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)), len(vals)


rows = []
for sh, g in eff.drop_duplicates(["world", "shift"]).groupby("shift"):
    g = g.reset_index(drop=True)
    for c in ["N", "mean_target_acc", "difficulty_sd", "n_sources_real"]:
        x, y = g.eff_rank.values, g[c].values
        r = float(stats.spearmanr(x, y)[0]); lo, hi, nb = boot(lambda i: stats.spearmanr(x[i], y[i])[0], len(g))
        rows.append(dict(shift=sh, a="eff_rank", b=c, spearman=r, lo=lo, hi=hi, k_worlds=len(g), n_boot_ok=nb))
conf = pd.DataFrame(rows); conf.to_csv(f"{R}/synthetic_fitted_rank_confound.csv", index=False); print(conf.round(3).to_string())

rows = []
for (pc, sh, f, des), g in [((p, s, f, d), g) for (p, s, f), g in eff.groupby(["predictor", "shift", "f"]) for d in ("strat", "random")]:
    g = g.reset_index(drop=True); y = g[f"pred_effect_{des}"].values; x = g.eff_rank.values
    sets = {"none": [], "N+mean_acc": ["N", "mean_target_acc"], "N+mean_acc+difficulty_sd": ["N", "mean_target_acc", "difficulty_sd"]}
    for name, cols in sets.items():
        Z = g[cols].values if cols else np.zeros((len(g), 0))
        r = partial(x, y, Z); lo, hi, nb = boot(lambda i: partial(x[i], y[i], Z[i]), len(g))
        rows.append(dict(predictor=pc, shift=sh, f=f, design=des, controls=name, spearman_or_partial=r, lo=lo, hi=hi, k_worlds=len(g), n_boot_ok=nb))
par = pd.DataFrame(rows); par.to_csv(f"{R}/synthetic_fitted_rank_partial.csv", index=False)
print(par.pivot_table(index=["predictor", "shift", "design", "f"], columns="controls", values="spearman_or_partial").round(2).to_string())
print(par[par.controls == "N+mean_acc"].assign(excl0=lambda d: (d.lo > 0) | (d.hi < 0)).groupby(["predictor", "design"]).excl0.sum())
