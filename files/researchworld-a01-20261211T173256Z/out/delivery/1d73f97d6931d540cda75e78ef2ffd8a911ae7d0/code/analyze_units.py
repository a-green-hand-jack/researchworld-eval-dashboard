"""R5 table: median B* per rule under each unit, rank order of rules per unit, Kendall tau between units, bootstrap CI (clusters: family) of the median.
Usage: analyze_units.py OUT_PREFIX UNITS_CSV [UNITS_CSV ...]"""
import sys, os
import numpy as np, pandas as pd
from scipy.stats import kendalltau
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb.families import helm_family, olb_family
from ltb.stats import cluster_boot
rows = []; ords = []
for f in sys.argv[2:]:
    d = pd.read_csv(f); board = d.board.iloc[0]; fam = helm_family if board == "helm" else olb_family
    d = d[np.isfinite(d.bstar) & (d.bstar > 0)]                      # targets already first are excluded
    for (rule, unit), g in d.groupby(["rule", "unit"]):
        pt, lo, hi = cluster_boot(g.bstar.values, [fam(t) for t in g.target], np.median, n=1000)
        rows.append(dict(board=board, rule=rule, unit=unit, n=len(g), bstar_median=pt, lo=lo, hi=hi))
R = pd.DataFrame(rows); R.to_csv(sys.argv[1] + "_bstar.csv", index=False)
for board, g in R.groupby("board"):
    P = g.pivot(index="rule", columns="unit", values="bstar_median")
    rk = P.rank()
    for a in P.columns:
        for b in P.columns:
            if a < b: ords.append(dict(board=board, unit_a=a, unit_b=b, kendall_tau=kendalltau(P[a], P[b])[0],
                                      order_a=" < ".join(P[a].sort_values().index), order_b=" < ".join(P[b].sort_values().index)))
T = pd.DataFrame(ords); T.to_csv(sys.argv[1] + "_tau.csv", index=False); print(R.round(3).to_string()); print(T.round(2).to_string())
