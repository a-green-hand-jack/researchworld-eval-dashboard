"""results/tables/T9_size_matched.csv from results/size_matched_<dataset>.csv: per board x rule, feasibility share and median
breadth fraction / depth under the cap without and with the size restriction, and the paired share of targets for which the size
restriction makes first place infeasible or more expensive (breadth)."""
import numpy as np, pandas as pd
D = pd.concat([pd.read_csv(f"results/size_matched_{d}.csv") for d in ["ollfine", "ollbbh24", "oll6raw"]])
rows = []
for (ds, rule), g in D.groupby(["dataset", "rule"]):
    a = g[g.cap == "full_best"].set_index("target"); b = g[g.cap == "size_matched"].set_index("target").loc[a.index]
    fa, fb = np.isfinite(a.breadth), np.isfinite(b.breadth)
    rows.append(dict(dataset=ds, rule=rule, n_targets=len(a), m=int(a.m.iloc[0]), feasible_full_best=fa.mean(), feasible_size_matched=fb.mean(),
                     lost_by_size_cap=(fa & ~fb).mean(), more_breadth_by_size_cap=(fa & fb & (b.breadth > a.breadth)).mean(),
                     breadth_frac_median_full_best=(a.breadth[fa] / a.m[fa]).median(), breadth_frac_median_size_matched=(b.breadth[fb] / b.m[fb]).median(),
                     depth_median_full_best=a.depth[fa].median(), depth_median_size_matched=b.depth[fb].median()))
T = pd.DataFrame(rows); T.to_csv("results/tables/T9_size_matched.csv", index=False)
pd.set_option("display.width", 250); print(T.round(3).to_string())
