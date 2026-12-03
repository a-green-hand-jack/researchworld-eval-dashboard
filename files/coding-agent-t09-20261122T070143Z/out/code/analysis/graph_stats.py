"""Descriptor table of the graphs used (instance 0 of each synthetic graph). Writes results/tables/graph_stats.csv."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code"))
import numpy as np, pandas as pd
import experiments as X
from nets import make_graph, ROOT

specs = [dict(kind="egofb"), dict(kind="stanford3"), dict(kind="er", n=4000, d=20), dict(kind="sbm", n=4000, d=20, K=20, mu=0.1),
         dict(kind="ba", n=4000, d=20), dict(kind="ws", n=4000, d=20, beta=0.1), dict(kind="ws", n=4000, d=20, beta=0.05),
         dict(kind="plc", n=4000, d=20, gam=2.5), dict(kind="plc", n=4000, d=20, gam=2.1), dict(kind="plc", n=4000, d=20, gam=3.5),
         dict(kind="er", n=4000, d=100)]
rows = []
for s in specs:
    net = make_graph(s, 0)
    st = net.stats(); st["graph"] = X.gname(s); st["d_harm"] = 1 / st["mean_inv_deg"]
    st["dmin"] = int(net.deg.min())
    rows.append(st)
df = pd.DataFrame(rows)
os.makedirs(os.path.join(ROOT, "results", "tables"), exist_ok=True)
df.to_csv(os.path.join(ROOT, "results", "tables", "graph_stats.csv"), index=False)
print(df.round(3).to_string())
