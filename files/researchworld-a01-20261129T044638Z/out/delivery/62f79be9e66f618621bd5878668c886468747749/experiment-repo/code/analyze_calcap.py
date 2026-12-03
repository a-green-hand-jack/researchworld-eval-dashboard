"""Calibrated per-task caps on olb_norm: feasible share per rule, median depth/breadth over feasible targets, and the share of targets for which the rule is dearer
in depth than every other rule class (infeasible = infinitely dear).  Usage: analyze_calcap.py CSV OUTDIR"""
import sys, numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of
D = pd.read_csv(sys.argv[1]); out = sys.argv[2]
D["family"] = [family_of("olb", t) for t in D.target]
rows = []
for (mode, bk, c), g in D.groupby(["mode", "bucket", "cap_mult"]):
    Kf = g.pivot(index=["target", "family"], columns="rule", values="K")
    Dp = g.pivot(index=["target", "family"], columns="rule", values="depth")
    dep = Dp.where(np.isfinite(Kf), np.inf)
    others = [r for r in dep.columns if r not in ("mean", "zmean", "geo")]
    fam = dep.index.get_level_values("family").values
    dear = ((dep["mean"] >= dep[others].max(axis=1)) & (dep["mean"] > 0)).astype(float)                 # infeasible rules count as infinitely dear
    e, lo, hi = cluster_boot(dear.values, fam, np.mean, B=1000)
    oth = Dp[others].where(np.isfinite(Kf[others].astype(float)))                                                       # feasible rules only; need the mean feasible and >= 1 other feasible
    ok = np.isfinite(Kf["mean"]) & oth.notna().any(axis=1)
    dear2 = (Dp["mean"] >= oth.max(axis=1)).astype(float)[ok]
    e2, lo2, hi2 = cluster_boot(dear2.values, fam[ok.values], np.mean, B=1000) if ok.sum() > 2 else (np.nan,) * 3
    for r in dep.columns:
        f = np.isfinite(Kf[r])
        rows.append(dict(mode=mode, bucket=bk, cap_mult=c, cap_total_points=float(g.cap_total.iloc[0]), rule=r, n_targets=len(f), feasible_share=float(f.mean()),
                         K_median=float(Kf[r][f].median()) if f.any() else np.nan, depth_median=float(Dp[r][f].median()) if f.any() else np.nan,
                         mean_dearest_share=e if r == "mean" else np.nan, mean_dearest_lo=lo if r == "mean" else np.nan, mean_dearest_hi=hi if r == "mean" else np.nan,
                         mean_dearest_among_feasible=e2 if r == "mean" else np.nan, mad_lo=lo2 if r == "mean" else np.nan, mad_hi=hi2 if r == "mean" else np.nan, mad_n=int(ok.sum()) if r == "mean" else np.nan))
R = pd.DataFrame(rows); R.to_csv(f"{out}/calcap_summary.csv", index=False)
pd.set_option("display.width", 250); print(R[(R["mode"] == "own") & (R.rule == "mean")].round(2).to_string())
