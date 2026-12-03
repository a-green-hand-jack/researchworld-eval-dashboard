"""Merge the raw per-split result files into the long files the figures read (results/per_target.parquet, results/rank_sets.parquet).
usage: python scripts/consolidate.py /hutian/results_raw results [/hutian/results_hiR/s0]   (3rd arg: higher-R re-runs that replace the R=100 core cells)
per_target: bench, split, fold, design, est, method, k, t, model, true_acc, bias, mse, var (= mse - bias^2, over draws), n_draws, mse_srs (closed form),
            ess_mult (= mse_srs / mse), log_ratio (NaN where true_acc is 0 or 1), D_nn, D_acc.
rank_sets : bench, split, fold, design, est, method, k, draw, spearman, kendall, top_overlap (SRS plain rows are the noise floor).
"""
import glob, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from data import BENCHES, load_bench
import analyze as A

raw, out = sys.argv[1], sys.argv[2]
hi = sys.argv[3] if len(sys.argv) > 3 else None
nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
T, R = A.load_raw(raw, hi)
T["n_draws"] = T.pop("R"); T = T.rename(columns={"acc": "true_acc"})
T["var"] = np.maximum(T["mse"] - T["bias"] ** 2, 0)
T["mse_srs"] = T["true_acc"] * (1 - T["true_acc"]) * (1 / T["k"] - 1 / T["bench"].map(nmap))
ok = T["mse_srs"] > 1e-12
T["ess_mult"] = np.where(ok, T["mse_srs"] / np.maximum(T["mse"], 1e-12), np.nan)
T["log_ratio"] = np.where(ok, np.log(np.maximum(T["mse"], 1e-12) / np.maximum(T["mse_srs"], 1e-12)), np.nan)
D = pd.read_csv(f"{out}/target_distances.csv")
T = T.merge(D[["bench", "split", "fold", "t", "model", "D_nn", "D_acc"]], on=["bench", "split", "fold", "t"], how="left")
T.to_parquet(f"{out}/per_target.parquet", compression="zstd", index=False)
R.to_parquet(f"{out}/rank_sets.parquet", compression="zstd", index=False)
print(len(T), len(R))
