"""E8 summary: results/raw/e8/*.npz -> results/e8_summary.csv (one row per cell and method).
Columns: n, N, R, method, coverage, cov_lo, cov_hi (Wilson 95%), valid (Wilson lower >= 0.94; at R=2000 only descriptive above ~0.96),
mean_width, ratio_vs_ppipp (paired mean of per-repetition width ratios; shipped scalar-lam PPI++ is the denominator), ci99_lo/hi
(repetition = the unit), ratio_vs_free (denominator ppipp_free_coord, the unclipped power-tuned lam for the age coordinate),
ci99_lo_free/hi_free, in_equiv (99% CI inside [0.97,1.03] vs ppipp), worthwhile (ratio <= 0.95 and both arms valid).
Usage: python3 scripts/summarize_e8.py [RAWDIR]"""
import sys, os, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize_e3 import wilson, Z99

raw = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e8"
rows = []
for fn in sorted(glob.glob(f"{raw}/census_income_*.npz")):
    z = np.load(fn); names = list(z["names"]); lo, hi, truth = z["lo"], z["hi"], float(z["truth"]); R = lo.shape[0]
    n, N = int(z["n"]), int(z["N"]); w = hi - lo; cov = (lo <= truth) & (truth <= hi)
    ip, ifr = names.index("ppipp"), names.index("ppipp_free_coord")
    vp = wilson(int(cov[:, ip].sum()), R)[0] >= 0.94
    for j, m in enumerate(names):
        r, rf = w[:, j] / w[:, ip], w[:, j] / w[:, ifr]
        se, sef = r.std(ddof=1) / np.sqrt(R), rf.std(ddof=1) / np.sqrt(R)
        k = int(cov[:, j].sum()); cl, ch = wilson(k, R)
        rows.append(dict(n=n, N=N, R=R, method=m, coverage=k / R, cov_lo=cl, cov_hi=ch, valid=int(cl >= 0.94), valid_ppipp=int(vp),
                         mean_width=w[:, j].mean(), ratio_vs_ppipp=r.mean(), ci99_lo=r.mean() - Z99 * se, ci99_hi=r.mean() + Z99 * se,
                         ratio_vs_free=rf.mean(), ci99_lo_free=rf.mean() - Z99 * sef, ci99_hi_free=rf.mean() + Z99 * sef,
                         in_equiv=int(r.mean() - Z99 * se >= 0.97 and r.mean() + Z99 * se <= 1.03),
                         worthwhile=int(r.mean() <= 0.95 and cl >= 0.94 and vp)))
s = pd.DataFrame(rows)
assert not s[["n", "N", "method"]].duplicated().any()
s.to_csv("results/e8_summary.csv", index=False)
print(s.round(4).to_string())
