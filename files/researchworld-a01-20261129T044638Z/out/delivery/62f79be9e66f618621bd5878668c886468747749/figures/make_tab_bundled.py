"""Appendix table tab_bundled: plans that lift a whole benchmark by one amount (bundled) against free per-sub-task plans on OLB-40 (29 targets).
Median depth(bundled)/depth(free) with 95% CI at each cap, over the targets feasible under both; n = number of those targets; plus the median breadth
K of the free plan and of the bundled plan (benchmarks, not sub-tasks: not comparable) at B = 20; B = 5 (few feasible targets) is in the CSV. Input: summary/bundled_summary.csv."""
import pandas as pd
from tabutil import *

d = pd.read_csv(f"{SUM}/bundled_summary.csv"); d["B"] = d.B.astype(str)
CAPS = ["10", "20", "100", "Bstar"]
HEAD = [" & \\multicolumn{4}{c}{depth(bundled) $\\div$ depth(free), median [95\\% CI]} & $K$ at $B=20$ \\\\",
        "\\cmidrule(lr){2-5}\\cmidrule(lr){6-6}", "Rule & $B=10$ & 20 & 100 & $B=B^*$ & free $\\to$ bundled \\\\"]
body = []
for r in ["mean", "zmean", "median", "min", "plural", "borda", "copeland"]:
    x = d[d.rule == r].set_index("B"); cells = []
    for c in CAPS:
        if c not in x.index or x.loc[c].n_both == 0 or not np.isfinite(x.loc[c].depth_ratio_med): cells.append(NA); continue
        y = x.loc[c]; cells.append(ci(y.depth_ratio_med, y.depth_ratio_lo, y.depth_ratio_hi, lambda v: num(v, 2) if v < 10 else num(v, 1)) + ("$^\\dagger$" if y.n_both < 15 else ""))
    k = x.loc["20"] if "20" in x.index else None
    kk = (kf(k.K_free_med), kf(k.K_bundled_med)) if k is not None and np.isfinite(k.K_free_med) else None
    body.append(f"{RN[r]} & " + " & ".join(cells) + (f" & {kk[0]} $\\to$ {kk[1]} \\\\" if kk else f" & {NA} \\\\"))
write("tab_bundled", HEAD, body, "lccccc", tabcolsep=3)
