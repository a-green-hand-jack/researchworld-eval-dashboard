"""How flat is the cost frontier?  For every (rule, target) of the common set (30 models at mean-ranking positions 2..31) with cost > 0:
ratio C(t, k*) / C(t, unrestricted), i.e. the cost of the cheapest plan that uses the minimum number of tasks over the cost of the unrestricted optimum.
1 = the frontier is flat from k* on (exact for the equal-weight mean, min and median, Props. P1-P3 of results/claims.md).
Usage: python frontier_flatness.py RESULTS   -> RESULTS/summary/frontier_flatness.csv   (ceiling 100)"""
import sys, os
import numpy as np, pandas as pd
R = sys.argv[1]
out = []
for ds in ("helm", "olb"):
    b = pd.read_csv(os.path.join(R, f"main_{ds}_100.csv"))
    c = sorted(b[(b.rule == "mean") & (b.init_rank <= 31)].target)
    f = pd.read_csv(os.path.join(R, f"frontier_{ds}_100.csv")); f = f[f.target.isin(c)]
    d = b[b.target.isin(c)].set_index(["rule", "target"])
    rows = []
    for (r, t), g in f.groupby(["rule", "target"]):
        full = d.loc[(r, t)].cost
        ck = g.sort_values("k").iloc[0]
        assert ck.k == d.loc[(r, t)].min_breadth
        rows.append(dict(rule=r, target=t, ratio=ck.cost / full))
    x = pd.DataFrame(rows)
    s = x.groupby("rule").ratio.agg(n="size", median="median", q75=lambda v: v.quantile(.75), max="max",
                                    share_flat=lambda v: float((v < 1 + 1e-9).mean())).reset_index()
    s.insert(0, "dataset", ds); out.append(s)
O = pd.concat(out); O.to_csv(os.path.join(R, "summary", "frontier_flatness.csv"), index=False)
print(O.round(2).to_string())
