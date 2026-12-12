"""H4 observed-graph error map (grid e17; PREREG.md addendum 3). Writes results/summary/h4_cells.csv: one row per cell x estimator with
bias, sd, RMSE, squared-bias share, exact projection bias on the observed graph (MC over the design) and measured/predicted ratio."""
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
df = pd.read_parquet("results/raw/e17.parquet")
m = df["tag"].str.extract(r"q([\d.]+)-w([\d.]+)-(\w+)")
df["q"], df["w2"], df["resp"] = m[0].astype(float), m[1].astype(float), m[2]
SCALE = 2.0
rows = []
for (kind, q, w2, resp), g in df.groupby(["graph.kind", "q", "w2", "resp"]):
    for est in ["DM", "REG-L", "REG-Q", "REG-G", "REG-O"]:
        e = g[est] - g["tau"]
        b, sd = e.mean(), e.std(ddof=1)
        rmse = float(np.sqrt((e ** 2).mean()))
        bp = g[f"{est}_biaspred"].mean() if f"{est}_biaspred" in g else np.nan
        rows.append(dict(graph=kind, q=q, w2=w2, resp=resp, est=est, n_rep=len(g), bias=b, bias_se=sd / np.sqrt(len(g)), sd=sd, rmse=rmse,
                         bias2_share=b * b / (b * b + sd * sd), bias_pred=bp, ratio_meas_pred=b / bp if bp and abs(bp) > 1e-3 else np.nan,
                         deg_obs=float(g["h4_deg_obs"].mean()), rmse_norm=rmse / SCALE))
out = pd.DataFrame(rows); out.to_csv("results/summary/h4_cells.csv", index=False)
pd.set_option("display.width", 200)
for resp in ["linear", "convex"]:
    for w2 in [0.0, 0.25, 0.5]:
        t = out[(out.resp == resp) & (out.w2 == w2) & out.est.isin(["REG-L", "REG-O", "DM"])].pivot_table(index=["graph", "q"], columns="est", values="rmse_norm")
        print(f"\n{resp}, w2={w2}: RMSE/scale"); print(t.round(3).to_string())
r = out[(out.est == "REG-L") & (out.w2 == 0.0)].pivot_table(index=["graph", "resp"], columns="q", values="rmse")
print("\nREG-L RMSE, w2=0, relative to q=0:"); print(r.div(r[0.0], axis=0).round(3))
b = out[(out.est == "REG-L") & (out.q > 0)][["graph", "resp", "w2", "q", "bias", "bias_pred", "ratio_meas_pred"]]
print("\nREG-L measured vs predicted (observed-graph projection) bias, q>0:"); print(b.round(3).to_string(index=False))
