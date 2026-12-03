"""Which pool quantiles sit at an atom of the distribution of Y (so that normal test-inversion intervals and the influence-function ceiling do not apply)?

For each (dataset, tau) of E1b/E8 writes results/quantile_atoms.csv: q = pool tau-quantile, mass_at_q = P(Y = q), F_lo = P(Y < q), F_hi = P(Y <= q),
atom_gap = max(F_hi - tau, tau - F_lo) (0 where the quantile solves F(q) = tau), atom_flag = atom_gap > ATOL (= 0.01).
Why: at an atom the sample quantile equals q with probability -> 1 (zero asymptotic variance), the influence function 1{Y<=q} - tau does not have mean 0,
and {theta: |F_n(theta) - tau| <= 1.96 se} excludes q once n is large; the threshold 0.01 was set after the census_education pilot showed this failure.
Usage: PWCI_DATA=... python scripts/e8_atoms.py [OUT]
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pwci.data import load

ATOL = 0.01
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "quantile_atoms.csv")
rows = []
for ds in ("gene_expression", "census_income", "census_education"):
    y = load(ds)[0]
    for t in (0.25, 0.5, 0.75):
        q = np.quantile(y, t, method="inverted_cdf")
        lo, hi = float((y < q).mean()), float((y <= q).mean())
        rows.append(dict(dataset=ds, estimand=f"quantile_{t}", tau=t, n_pool=len(y), n_distinct_y=len(np.unique(y)), q=q, mass_at_q=hi - lo, F_lo=lo, F_hi=hi,
                         atom_gap=max(hi - t, t - lo, 0.0), atom_flag=bool(max(hi - t, t - lo, 0.0) > ATOL), atom_criterion=f"atom_gap = max(F(q)-tau, tau-F(q-)) > {ATOL}: gap of the distribution function of Y across tau at q"))
pd.DataFrame(rows).to_csv(OUT, index=False, float_format="%.6g")
print(pd.DataFrame(rows).to_string())
