#!/usr/bin/env python3
"""Coreset sizes returned by the released `benchpred` methods (meta['info'][<method>_coreset_size] of each partition file written by
benchpred_check.py), per cell (S = all, 30, 10; k = 50 requested) and method: the number of items actually used for the estimate.
A method that returns fewer than k items (metabench: one item per quantile bin of the S source abilities, so at most S - 1; lasso: the
non-zero coefficients) is compared with ours at k = 50, so its row of benchpred_summary*.csv is not at equal k.  Later --bp directories
replace earlier ones for the same partition and method (as in bp_merge.py).

usage: bp_coreset_sizes.py --bp /hutian/results_bp /hutian/results_bp_fast --out results/tidy_bp/benchpred_coreset_sizes.csv
"""
import argparse, glob, json, os
import numpy as np, pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--bp", nargs="+", default=["/hutian/results_bp"])
ap.add_argument("--out", default="results/tidy_bp/benchpred_coreset_sizes.csv")
a = ap.parse_args()
rec = {}
for d in a.bp:
    for f in sorted(glob.glob(os.path.join(d, "*", "interp_S*_p*.npz"))):
        if f.endswith(".tmp.npz"):
            continue
        b = os.path.basename(os.path.dirname(f))
        cell, p = os.path.basename(f)[:-4].split("_p")
        info = json.loads(str(np.load(f, allow_pickle=True)["meta"]))["info"]
        for key, v in info.items():
            if key.endswith("_coreset_size"):
                rec[(cell, b, int(p), key[:-len("_coreset_size")])] = float(np.mean(v))
df = pd.DataFrame([dict(cell=c, benchmark=b, partition=p, method=m, coreset_size=v) for (c, b, p, m), v in rec.items()])
g = df.groupby(["cell", "method", "benchmark"]).coreset_size
out = g.agg(n_partitions="count", mean="mean", min="min", max="max").reset_index()
out.to_csv(a.out, index=False)
s = df.groupby(["cell", "method"]).coreset_size.agg(["count", "mean", "min", "max"])
print(s.round(1))
