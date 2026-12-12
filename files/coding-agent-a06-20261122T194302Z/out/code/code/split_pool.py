"""Split-pool sensitivity (DESIGN section 4): the headline cells recomputed on the two disjoint halves of the 2000-question pool
(R=1000, n=100, m in {15,90}); shows how much of the results is due to the particular pool. -> results/tables/split_pool.csv"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from run_experiments import load_Y, MODEL
from simlib import RealWorld, run_cell, summarize
Y = load_Y(MODEL["r15"], 2000); rows = []
for h, sl in [("first1000", slice(0, 1000)), ("last1000", slice(1000, 2000))]:
    w = RealWorld(Y[sl])
    for m in (15, 90):
        recs = run_cell(w, 100, m, "grid", 1000, 4242 + m, do_cond=False)
        for k in ["m0", "m1_0.5", "m2", "m3", "m4", "m6"]:
            s = summarize(recs, k); rows.append(dict(half=h, n=100, m=m, method=k, bias=100 * s["bias"], bias_se=100 * s["bias_se"], cover=s["cover"], rmse=100 * s["rmse"], width=100 * s["width"], theta_sd=100 * w.theta.std(), mean_acc=100 * w.theta.mean()))
df = pd.DataFrame(rows); df.to_csv("/work/results/tables/split_pool.csv", index=False); print(df.round(2).to_string())
