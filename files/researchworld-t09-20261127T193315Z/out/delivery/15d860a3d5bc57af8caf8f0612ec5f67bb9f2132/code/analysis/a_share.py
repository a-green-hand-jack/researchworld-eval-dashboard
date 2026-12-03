"""Bias vs variance share of the MSE of REG-L (headline question: which one sets the error?).
Per cell: share = bias^2 / (bias^2 + sd^2) from the *_errors tables (E5, E8, E10, E11; est=L) and from E4_cells (sigma=1).
Writes results/tables/bias_variance_share.csv and prints the distribution by grid."""
import numpy as np
import pandas as pd

T = "results/tables"
rows = []
for g in ("E5", "E8", "E10", "E11"):
    e = pd.read_csv(f"{T}/{g}_errors.csv")
    e = e[e.est == "L"].copy()
    e["grid"] = g
    e["share"] = e.bias ** 2 / (e.bias ** 2 + e.sd ** 2)
    keys = [c for c in ("fam", "v", "n_", "shape", "miss", "false", "w2") if c in e]
    e["cell"] = e[keys].astype(str).agg("/".join, axis=1)
    rows.append(e[["grid", "cell", "bias", "sd", "share"]])
c = pd.read_csv(f"{T}/E4_cells.csv")
c = c[c.sigma == 1.0].copy()
c["grid"] = "E4"
c["cell"] = c.fam + "/d" + c.dnom.astype(str) + "/p" + c.p.astype(str)
c["bias"], c["sd"] = c.bias_L, c.sd_L
c["share"] = c.bias ** 2 / (c.bias ** 2 + c.sd ** 2)
rows.append(c[["grid", "cell", "bias", "sd", "share"]])
out = pd.concat(rows, ignore_index=True)
out.to_csv(f"{T}/bias_variance_share.csv", index=False)
q = out.groupby("grid").share.describe(percentiles=[.25, .5, .75])[["count", "25%", "50%", "75%"]]
q["share>0.5"] = out.groupby("grid").share.apply(lambda s: (s > 0.5).mean())
print(q.round(3))
print("all cells: share>0.5:", round((out.share > 0.5).mean(), 3), " median", round(out.share.median(), 3))
