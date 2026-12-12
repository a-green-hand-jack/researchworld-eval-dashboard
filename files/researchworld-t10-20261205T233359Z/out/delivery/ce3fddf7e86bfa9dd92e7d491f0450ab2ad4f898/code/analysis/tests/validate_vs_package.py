"""Own PPI / PPI++ implementations vs ppi-python==0.2.3 on identical draws (mean and quantile). Output: results/validate_vs_package.csv"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from ppi_py import ppi_mean_ci, ppi_quantile_ci
from calppi.pools import get_source
from calppi.estimators import combine, crossing_ci, sort_and_stats, C95
from calppi.sim import make_grid

rows = []
for name, n, N in [("gene_expression", 300, 3000), ("census_income", 500, 5000), ("galaxies", 300, 3000), ("synth_tanh", 300, 3000)]:
    src = get_source(name)
    for r in range(30):
        rng = np.random.default_rng([7, r])
        fL, YL, fU = src.draw(rng, n, N)
        S = sort_and_stats(fL, YL, fU, 5, np.zeros(1), True, True, rng)
        for arm, ctrl, lam, kw in [("ppi", "lin", 1.0, dict(lam=1)), ("ppipp", "lin", "tuned", dict())]:
            e, s = combine(*S, n, N, ctrl, lam)
            lo, hi = ppi_mean_ci(YL, fL, fU, alpha=0.05, **kw)
            rows.append(dict(source=name, rep=r, est="mean", arm=arm, own_lo=e[0] - C95 * s[0], own_hi=e[0] + C95 * s[0], pkg_lo=float(np.ravel(lo)[0]), pkg_hi=float(np.ravel(hi)[0])))
        if name in ("gene_expression", "census_income", "synth_tanh"):
            grid = make_grid(YL, fL, fU, 800)
            S = sort_and_stats(fL, YL, fU, 5, grid, True, False, rng)
            e, s = combine(*S, n, N, "lin", 1.0)
            for q in (0.25, 0.5, 0.75):
                lo, hi, _ = crossing_ci(grid, e, s, q, C95)
                try:
                    plo, phi = ppi_quantile_ci(YL, fL, fU, q, alpha=0.05)
                except IndexError:  # package raises when no grid point is accepted
                    plo, phi = np.nan, np.nan
                rows.append(dict(source=name, rep=r, est=f"q{q}", arm="ppi", own_lo=lo, own_hi=hi, pkg_lo=float(plo), pkg_hi=float(phi)))
df = pd.DataFrame(rows)
df["own_w"] = df.own_hi - df.own_lo; df["pkg_w"] = df.pkg_hi - df.pkg_lo
df["w_ratio"] = df.own_w / df.pkg_w
df.to_csv(os.path.join(RESULTS, "validate_vs_package_raw.csv"), index=False)
g = df.groupby(["source", "est", "arm"]).agg(width_ratio_mean=("w_ratio", "mean"), width_ratio_min=("w_ratio", "min"), width_ratio_max=("w_ratio", "max"),
    max_abs_end_diff_rel=("own_lo", lambda x: 0.0)).drop(columns="max_abs_end_diff_rel")
df["end_diff_rel"] = (np.abs(df.own_lo - df.pkg_lo) + np.abs(df.own_hi - df.pkg_hi)) / df.pkg_w
g["median_end_diff_over_width"] = df.groupby(["source", "est", "arm"]).end_diff_rel.median()
g["max_end_diff_over_width"] = df.groupby(["source", "est", "arm"]).end_diff_rel.max()
g.to_csv(os.path.join(RESULTS, "validate_vs_package.csv"))
print(g.round(4).to_string())
