"""Expand the per-replicate raw arrays (results/*_raw.npz, one float32 vector of GATE estimates per cell x estimator;
key = block|graph|graph_seed|mechanism|bd<beta_deg>|u<sd_u>|p<p>|s<sigma>|estimator|n|dbar  for core/public/nsweep,
design|graph|mechanism|design|estimator for C4) into a long table: one row per (cell, estimator, replicate).
Usage: python experiments/raw_to_long.py results/core_er_raw.npz out.parquet"""
import sys
import numpy as np
import pandas as pd

z = np.load(sys.argv[1])
parts = []
for k in z.files:
    v = z[k]
    f = k.split("|")
    parts.append(pd.DataFrame({"key": k, "rep": np.arange(len(v)), "gate_hat": v}))
df = pd.concat(parts, ignore_index=True)
df.to_parquet(sys.argv[2], index=False)
print(len(df), "rows ->", sys.argv[2])
