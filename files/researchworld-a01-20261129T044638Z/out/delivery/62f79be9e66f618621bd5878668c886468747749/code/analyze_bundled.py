"""Plan granularity on OLB sub-tasks: free plans (each of the 40 sub-tasks lifted on its own) vs bundled plans (all sub-tasks of a benchmark lifted by one common amount).
Usage: analyze_bundled.py BUNDLED_DIR OUTDIR.  Per rule and cap B: feasible shares, median K and depth for each plan class, and the paired ratios bundled/free (cluster bootstrap by family).
Output: bundled_summary.csv; rows with B == "Bstar" hold the minimum feasible cap in points in the K_*_med columns (median over targets).  K_bundled counts benchmarks (<= 6), K_free counts sub-tasks: the two are NOT comparable as counts of tasks; depth and feasibility are.  Bundled depth is sum |g| lam_g, caps not netted."""
import sys, glob, os
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of
src, out = sys.argv[1:3]
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{src}/bundled_*.csv"))], ignore_index=True)
D["family"] = [family_of("olb_sub", t) for t in D.target]
rows = []
for r in ["mean", "zmean", "median", "min", "plural", "borda", "copeland"]:
    d = D[D.rule == r]
    for B in (5, 10, 20, 100):
        if f"K_free@{B}" not in d or d[f"K_free@{B}"].isna().all(): continue
        kf, kb = d[f"K_free@{B}"].astype(float), d[f"K_bundled@{B}"].astype(float)
        df, db = d[f"depth_free@{B}"].astype(float), d[f"depth_bundled@{B}"].astype(float)
        ok = np.isfinite(kf) & np.isfinite(kb) & (df > 0)
        row = dict(rule=r, B=B, n=len(d), feasible_free=float(np.isfinite(kf).mean()), feasible_bundled=float(np.isfinite(kb).mean()), n_both=int(ok.sum()),
                   K_free_med=float(np.median(kf[np.isfinite(kf)])) if np.isfinite(kf).any() else np.nan,
                   K_bundled_med=float(np.median(kb[np.isfinite(kb)])) if np.isfinite(kb).any() else np.nan)
        if ok.sum() > 2:
            row["depth_ratio_med"], row["depth_ratio_lo"], row["depth_ratio_hi"] = cluster_boot((db[ok] / df[ok]).values, d.family[ok].values, np.median)
        rows.append(row)
    if "Bstar_free" in d and d.Bstar_free.notna().any():
        bf, bb = d.Bstar_free.astype(float), d.Bstar_bundled.astype(float); ok = np.isfinite(bf) & np.isfinite(bb) & (bf > 0)
        rows.append(dict(rule=r, B="Bstar", n=len(d), feasible_free=float(np.isfinite(bf).mean()), feasible_bundled=float(np.isfinite(bb).mean()), n_both=int(ok.sum()), K_free_med=float(np.median(bf[np.isfinite(bf)])), K_bundled_med=float(np.median(bb[np.isfinite(bb)])),
                         **dict(zip(("depth_ratio_med", "depth_ratio_lo", "depth_ratio_hi"), cluster_boot((bb[ok] / bf[ok]).values, d.family[ok].values, np.median) if ok.sum() > 2 else (np.nan,) * 3))))
T = pd.DataFrame(rows); T.to_csv(f"{out}/bundled_summary.csv", index=False)
pd.set_option("display.width", 250); print(T.round(2).to_string())
