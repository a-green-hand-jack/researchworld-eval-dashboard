"""Spillover recovered (grid e15; PREREG.md addendum 2, D): fraction of the indirect effect gamma recovered, (tau_hat - beta)/gamma = 1 + bias/gamma with bias = tau_hat - tau (DM recovers 0, an unbiased estimator 1), and RMSE/gamma, for REG-L, REG-Q, REG-O and DM
against gamma/beta.  Writes results/summary/gamma_recovered.csv."""
import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from netgate.summ import boot_ci  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); a = ap.parse_args()
if a.partial:
    from netgate.summ import load_partial
    df = load_partial("e15", "/hutian/work")
else:
    df = pd.read_parquet("results/raw/e15.parquet")
rows = []
for key, g in df.groupby(["graph.d", "design.p", "out.shape", "out.gamma"]):
    d, p, shape, gm = key
    for nm in ["REG-L", "REG-Q", "REG-O", "DM"]:
        e = (g[nm] - g["tau"]).to_numpy()
        e = e[~np.isnan(e)]
        lo, hi = boot_ci(e, lambda v: np.sqrt(np.mean(v ** 2)), B=200)
        rows.append(dict(d=d, p=p, shape=shape, gamma=gm, est=nm, n=len(e), bias=e.mean(), sd=e.std(ddof=1), rmse=np.sqrt(np.mean(e ** 2)), rmse_lo=lo, rmse_hi=hi,
                         recovered=1 + e.mean() / gm, recovered_se=e.std(ddof=1) / np.sqrt(len(e)) / gm, rmse_over_gamma=np.sqrt(np.mean(e ** 2)) / gm,
                         bias_pred=float(g[nm + "_biaspred"].mean()) if nm + "_biaspred" in g else np.nan))
out = pd.DataFrame(rows)
out.to_csv("results/summary/gamma_recovered.csv", index=False)
pd.set_option("display.width", 200)
print(out[(out["d"] == 20) & (out["p"] == 0.5)].pivot_table(index=["shape", "gamma"], columns="est", values="recovered").round(3))
print(out[(out["d"] == 20) & (out["p"] == 0.25)].pivot_table(index=["shape", "gamma"], columns="est", values="recovered").round(3))
