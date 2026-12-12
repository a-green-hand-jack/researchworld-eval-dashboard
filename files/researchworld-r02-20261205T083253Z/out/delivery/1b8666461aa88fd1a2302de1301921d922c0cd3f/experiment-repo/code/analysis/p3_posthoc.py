"""P3, post-hoc (NOT pre-registered; docs/P3_PREREGISTRATION.md): absolute size of the across-measure spread at the largest kappa on the restricted set, with the 95% replicate-bootstrap interval of the spread, against the flip margin 0.1 used in C2. Added because the pre-registered ratio test has no power when the spread at the smaller kappa is already near the noise floor of a max-min of three noisy means (the bootstrap spread is biased upward when the true spread is ~0).
Output: results/claims/P3_posthoc_abs_spread.csv (family, method, restriction, kappa, spread, ci_lo, ci_hi, n_pairs, min_frac_kept, below_margin = ci_hi <= 0.1)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from c2_summary import load, MEAS
from p3_spread import FAM, rep_means, spread_of, B
rng = np.random.default_rng(20261207); rows = []
for fam in ("D=3, s=1", "D=10, s=1", "D=5, s=1"):
    f = FAM[fam]; D = f["D"]; m0 = 0.5 / D
    for k in (100, 300) if D != 3 else (50, 100, 300):
        d = load(f"results/size/{f['cells'][k]}.parquet")
        for restr, mask in (("restricted", d.min_yhat >= m0), ("unrestricted", None)):
            rm = rep_means(d, mask)
            for me, per in rm.items():
                if me == "split-L2" or not all(len(per[m]) > 1 for m in MEAS): continue
                bs = np.array([spread_of(per, rng) for _ in range(B)])
                rows.append(dict(family=fam, restriction=restr, kappa=k, method=me, spread=spread_of(per), ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), n_pairs=per["n"],
                                 min_frac_kept=min(per["kept"].values()), below_margin=bool(np.percentile(bs, 97.5) <= 0.1)))
O = pd.DataFrame(rows); O.to_csv("results/claims/P3_posthoc_abs_spread.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); print(O.round(3).to_string())
