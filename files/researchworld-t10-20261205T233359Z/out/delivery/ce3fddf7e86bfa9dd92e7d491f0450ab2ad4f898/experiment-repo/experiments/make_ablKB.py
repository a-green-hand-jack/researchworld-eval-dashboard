"""Summarise the K/B ablation (results/ablKB/*.npz, 400 repetitions) into results/ablKB.csv.

Quantile levels 0.1, 0.5, 0.9 (the only levels present in every ablation file; 0.25/0.75 are missing from files run under an earlier level grid).
One row per (dataset, n, N, K, B, estimand, q, method): coverage (Wilson interval), mean width, and the width ratio to PPI++ on the same draws
(mean: z interval; quantile: the primary rule, rearranged CDF + null variance, c=1.96). Methods: calppi (K-fold cross-fit, K and B vary) and calppi_bin.
"""
import sys, glob, json, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.summarize import wilson
import numpy as np, pandas as pd

Z95 = 1.959964
rows = []
for p in sorted(glob.glob(os.path.join(RESULTS, "ablKB", "*.npz"))):
    d = np.load(p, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    arms, R = meta["arms"], d["mean_est"].shape[0]
    cg = np.array(meta["cgrid"]); i95 = int(np.where(np.isclose(cg, 1.96))[0][0])
    t = meta["truth_mean"]
    est, se = d["mean_est"], d["mean_se"]
    wpp = 2 * Z95 * se[:, arms.index("ppipp")]
    for m, a in (("calppi", "calppi"), ("calppi_bin", "calppi_bin")):
        i = arms.index(a)
        lo, hi = est[:, i] - Z95 * se[:, i], est[:, i] + Z95 * se[:, i]
        cov = (lo <= t) & (t <= hi)
        l, h = wilson(cov.sum(), R)
        rows.append(dict(dataset=meta["source"], n=meta["n"], N=meta["N"], K=meta["K"], B=meta["B"], estimand="mean", q=np.nan, method=m,
                         coverage=cov.mean(), cov_lo=l, cov_hi=h, mean_width=(hi - lo).mean(), width_ratio_vs_ppipp=((hi - lo) / wpp).mean(), n_reps=R))
    tq = np.array(meta["truth_q"])
    for iq, q in enumerate(meta["qs"]):
        if q not in (0.1, 0.5, 0.9) or not meta["q_valid"][iq]:
            continue
        ref = d["q_hi"][:, arms.index("ppipp_rn"), iq, i95].astype(float) - d["q_lo"][:, arms.index("ppipp_rn"), iq, i95].astype(float)
        for m, a in (("calppi", "calppi_rn"), ("calppi_bin", "calppi_bin_rn")):
            i = arms.index(a)
            lo, hi = d["q_lo"][:, i, iq, i95].astype(float), d["q_hi"][:, i, iq, i95].astype(float)
            cov = (lo <= tq[iq]) & (tq[iq] <= hi)
            l, h = wilson(cov.sum(), R)
            rows.append(dict(dataset=meta["source"], n=meta["n"], N=meta["N"], K=meta["K"], B=meta["B"], estimand="quantile", q=q, method=m,
                             coverage=cov.mean(), cov_lo=l, cov_hi=h, mean_width=(hi - lo).mean(), width_ratio_vs_ppipp=((hi - lo) / ref).mean(), n_reps=R))
df = pd.DataFrame(rows).sort_values(["dataset", "estimand", "q", "method", "n", "K", "B"])
df.to_csv(os.path.join(RESULTS, "ablKB.csv"), index=False)
print(len(df), "rows")
