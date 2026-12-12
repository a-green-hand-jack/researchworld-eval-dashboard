"""Sensitivity of R1 to solver-time-limit rows. usage: tl_sensitivity.py RAWDIR OUT.csv
Copeland/Borda rows that hit the MILP time limit are feasible plans (upper bounds on breadth). For each board/rule: share of targets needing more breadth than the
reference (b = median B* of the mean family, c = 1), over all targets and over targets whose row was solved to optimality."""
import sys, glob
import numpy as np, pandas as pd
RAW, OUT = sys.argv[1], sys.argv[2]
d = pd.concat([pd.read_csv(f) for f in glob.glob(f"{RAW}/r1_*.csv")])
d = d[(d.objective == "breadth") & (d.c == 1.0)].copy()
d["kf"] = np.where(d.feasible, d.k / d.m, 1.0); d["tl"] = d.mip_gap > 1e-4
out = []
for bd, ref in [("helm", "mean"), ("m39", "meanh"), ("m6raw", "mean")]:
    g = d[d.board == bd]; ix = ["target", "model"]
    K = g.pivot_table(index=ix, columns="rule", values="kf"); T = g.pivot_table(index=ix, columns="rule", values="tl"); G = g.pivot_table(index=ix, columns="rule", values="gap0")
    for r in ["copeland", "borda"]:
        use = (G[[ref, r]] > 0).all(axis=1); diff = (K[r] - K[ref])[use]; ok = ~T[r][use].astype(bool)
        out.append(dict(board=bd, rule=r, reference=ref, n_all=len(diff), n_time_limited=int((~ok).sum()), share_all=(diff > 1e-12).mean(), mean_diff_all=diff.mean(),
                        share_optimal_only=(diff[ok] > 1e-12).mean(), mean_diff_optimal_only=diff[ok].mean()))
pd.DataFrame(out).to_csv(OUT, index=False)
