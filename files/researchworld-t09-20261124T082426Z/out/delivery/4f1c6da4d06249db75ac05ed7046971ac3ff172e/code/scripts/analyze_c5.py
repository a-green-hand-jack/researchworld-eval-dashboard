"""C5 (grid e6): method x mechanism map. Needs results/summary/e6.csv (python scripts/summarize.py e6).
Writes results/summary/c5_table.csv (per mechanism x estimator: median / worst normalised RMSE over graphs with the worst cell's bootstrap CI,
median |bias_norm|, median RMSE relative to DM and to REG-L, number of graphs where it beats DM / REG-L with non-overlapping CIs) and c5_cells.csv (every cell)."""
import os

import numpy as np
import pandas as pd

root = os.path.join(os.path.dirname(__file__), "..")
s = pd.read_csv(os.path.join(root, "results/summary/e6.csv"))
s = s[s.rmse_norm.notna()].copy()  # HT-exact is a variance bound (no error), REG-GCN is not run on stanford3
s["graph"] = s["graph.kind"]
s["mechanism"] = s["tag"]
k = ["graph", "mechanism"]
dm = s[s.est == "DM"].set_index(k).sort_index()
rl = s[s.est == "REG-L"].set_index(k).sort_index()
for nm, ref in (("dm", dm), ("regl", rl)):
    s[f"rel_{nm}"] = [r.rmse / ref.loc[(r.graph, r.mechanism), "rmse"] for r in s.itertuples()]
    s[f"beats_{nm}"] = [r.rmse_hi < ref.loc[(r.graph, r.mechanism), "rmse_lo"] for r in s.itertuples()]
    s[f"loses_{nm}"] = [r.rmse_lo > ref.loc[(r.graph, r.mechanism), "rmse_hi"] for r in s.itertuples()]
s.to_csv(os.path.join(root, "results/summary/c5_cells.csv"), index=False)
rows = []
for (m, e), g in s.groupby(["mechanism", "est"]):
    w = g.loc[g.rmse_norm.idxmax()]
    rows.append(dict(mechanism=m, est=e, n_graphs=len(g), median_rmse_norm=g.rmse_norm.median(), worst_rmse_norm=w.rmse_norm, worst_lo=w.rmse_norm_lo,
                     worst_hi=w.rmse_norm_hi, worst_graph=w.graph, median_abs_bias_norm=g.bias_norm.abs().median(),
                     median_rel_dm=g.rel_dm.median(), median_rel_regl=g.rel_regl.median(),
                     n_beats_dm=int(g.beats_dm.sum()), n_loses_dm=int(g.loses_dm.sum()), n_beats_regl=int(g.beats_regl.sum()), n_loses_regl=int(g.loses_regl.sum())))
t = pd.DataFrame(rows)
t.to_csv(os.path.join(root, "results/summary/c5_table.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(t.round(3).to_string())
