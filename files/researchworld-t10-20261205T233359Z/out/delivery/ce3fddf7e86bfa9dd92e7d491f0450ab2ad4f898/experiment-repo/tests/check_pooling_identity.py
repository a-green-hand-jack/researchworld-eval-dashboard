"""Numerical check of the pooling identity (idea-repo#4): with a FIXED control g, the pooled estimator
   psi_bar_L - (g_bar_L - g_bar_{L u U})    equals the PPI++ estimator psi_bar_L - lam (g_bar_L - g_bar_U) at lam = N/(n+N).
Checked for the mean (g = f) and for CDF values (g = 1{f <= t}, t at five quantiles of Y on L) on real pools, 200 draws each (n=200, N=2000).
Both are algebraically identical, so the differences are floating-point; the point is that the PPI++ arm with tuned lambda contains the pooled estimator. Writes results/pooling_identity.csv (max absolute differences)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS
from calppi.pools import get_source

rows = []
for name in ["gene_expression", "census_income", "acs_income", "california_housing"]:
    src = get_source(name)
    d_est, d_est_t = 0.0, 0.0
    for r in range(200):
        rng = np.random.default_rng([99, r])
        fL, YL, fU = src.draw(rng, 200, 2000)
        n, N = len(fL), len(fU); kap = N / (n + N)
        for psi, gL, gU, tag in [(YL, fL, fU, "mean")] + [((YL <= t).astype(float), (fL <= t).astype(float), (fU <= t).astype(float), "cdf") for t in np.quantile(YL, [0.1, 0.25, 0.5, 0.75, 0.9])]:
            pooled = psi.mean() - (gL.mean() - np.concatenate([gL, gU]).mean())
            ppipp = psi.mean() - kap * (gL.mean() - gU.mean())
            if tag == "mean":
                d_est = max(d_est, abs(pooled - ppipp))
            else:
                d_est_t = max(d_est_t, abs(pooled - ppipp))
    rows.append(dict(dataset=name, draws=200, n=200, N=2000, max_abs_diff_estimate_mean=d_est, max_abs_diff_estimate_cdf=d_est_t))
pd.DataFrame(rows).to_csv(os.path.join(RESULTS, "pooling_identity.csv"), index=False)
print(pd.DataFrame(rows))
