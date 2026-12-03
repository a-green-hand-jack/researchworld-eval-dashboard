"""Population ceiling of the OLS coefficients of census_income at the extra E8 cells n = 3000 (Outline v15): N/n = 1 and N/n = 3 (N = 9000).
Usage: e8_ceiling_ols_n3000.py OUTCSV.   Re-runs the E1b OLS screen of census_income with the same seed and rng stream as `e1b_screen_ols_quantile.py` (census_income OLS is its first
block) and evaluates the ceiling ratio at (n, N) in {(3000, 3000), (3000, 9000)}.  The ceiling depends on (n, N) only through N/n, so N/n = 1 must equal the E1b values
(headroom_screen_secondary.csv); that is asserted."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e1b_screen_ols_quantile as E1
E1.GRID = [(3000, 3000), (3000, 9000)]
rows = E1.ols("census_income", np.random.default_rng(E1.SEED))
df = pd.DataFrame(rows)[["dataset", "estimand", "calibrator", "step", "n", "N", "N_over_n", "width_ratio_ceiling", "width_ratio_ceiling_lo", "width_ratio_ceiling_hi"]]
ref = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "headroom_screen_secondary.csv"))
ref = ref[(ref.dataset == "census_income") & (ref.N_over_n == 1) & (ref.n == 100)].set_index(["estimand", "step"]).width_ratio_ceiling
chk = df[df.N_over_n == 1].set_index(["estimand", "step"]).width_ratio_ceiling
d = (chk - ref.reindex(chk.index)).abs().max()
print("max |ceiling(N/n=1, n=3000) - E1b value| =", d)
assert d < 1e-5       # the E1b csv is written with 6 significant digits
df.to_csv(sys.argv[1], index=False)
print(df.to_string())
