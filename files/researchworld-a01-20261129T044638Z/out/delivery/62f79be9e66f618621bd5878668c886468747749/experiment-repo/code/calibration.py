"""Calibrate the scale of a plausible per-task boost from observed fine-tune/base pairs on the Open LLM Leaderboard.
A pair = a model whose `Base Model` is itself a row of the board (resolved by fullname).  Writes results/calibration_*.csv"""
import os, sys
import numpy as np, pandas as pd
import data

out = sys.argv[1] if len(sys.argv) > 1 else "results"
os.makedirs(out, exist_ok=True)
b = data.olb(True); d = b.meta.copy(); S = b.S * 100
d["idx"] = range(len(d))
full = d.drop_duplicates("fullname").set_index("fullname")["idx"]
d["pidx"] = d["Base Model"].map(full)
pairs = d[d["pidx"].notna() & (d["fullname"] != d["Base Model"])].copy()
pairs["pidx"] = pairs["pidx"].astype(int)
G = S[pairs.idx.values] - S[pairs.pidx.values]
pairs["parent_B"] = d.loc[pairs.pidx, "#Params (B)"].values
bins = [0, 3, 10, 30, 1e9]; labels = ["<3B", "3-10B", "10-30B", ">30B"]
pairs["bucket"] = pd.cut(pairs["parent_B"], bins, labels=labels)
sigma = S.std(0, ddof=1)
rows = []
for bk in [None] + labels:
    sel = np.ones(len(pairs), bool) if bk is None else (pairs["bucket"] == bk).values
    if sel.sum() == 0: continue
    for j, tname in enumerate(b.tasks):
        g = G[sel, j]
        rows.append(dict(bucket=bk or "all", task=tname, n_pairs=int(sel.sum()),
                         n_bases=int(pairs.loc[sel, "Base Model"].nunique()),
                         frac_pos=float((g > 0).mean()), p50=float(np.quantile(g, .5)), p90=float(np.quantile(g, .9)),
                         p95=float(np.quantile(g, .95)), p99=float(np.quantile(g, .99)), max=float(g.max()),
                         sigma_board=float(sigma[j]), p95_sigma=float(np.quantile(g, .95) / sigma[j])))
pd.DataFrame(rows).to_csv(f"{out}/calibration_gains.csv", index=False)
# base-clustered: per-base median gain (one number per base) so that a few bases do not dominate
pairs[[f"gain_{t}" for t in b.tasks]] = G
pairs["max_gain"] = G.max(1)
agg = pairs.groupby("Base Model").agg(n=("idx", "size"), parent_B=("parent_B", "first"),
                                      **{f"med_{t}": (f"gain_{t}", "median") for t in b.tasks}).reset_index()
agg.to_csv(f"{out}/calibration_by_base.csv", index=False)
pairs[["fullname", "Base Model", "parent_B", "bucket", "Type"] + [f"gain_{t}" for t in b.tasks]].to_csv(f"{out}/calibration_pairs.csv", index=False)
print(len(pairs), "pairs,", pairs["Base Model"].nunique(), "bases")
print(pd.DataFrame(rows).query("bucket=='all'").round(1).to_string())
print(pairs.groupby("bucket", observed=True).agg(n=("idx", "size"), bases=("Base Model", "nunique")))
