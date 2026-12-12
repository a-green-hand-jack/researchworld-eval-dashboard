"""E7: structure ablation.  Break the cross-task correlation of a leaderboard by permuting every task column
independently over models (column marginals unchanged), then repeat the cost-to-first measurement for the
models at positions 2..10 of each rule.  Usage: python run_null.py DATASET OUTDIR [NPROC] [DRAWS]"""
import sys, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from exp_common import *
from data import load

dataset, out = sys.argv[1:3]
nproc = int(sys.argv[3]) if len(sys.argv) > 3 else 4
DRAWS = int(sys.argv[4]) if len(sys.argv) > 4 else 20
D = load(dataset); S0 = D["S"]

def work(d):
    rng = np.random.default_rng(777 + d)
    S = np.column_stack([rng.permutation(S0[:, j]) for j in range(S0.shape[1])]) if d >= 0 else S0
    rows = costs_for_positions(S, rule_set(S), positions=range(1, 10), cap=100.0, time_limit=30)
    for r in rows: r.update(draw=d)
    return rows

if __name__ == "__main__":
    with Pool(nproc) as p: res = p.map(work, range(-1, DRAWS), chunksize=1)     # draw -1 = the real leaderboard
    os.makedirs(out, exist_ok=True)
    pd.DataFrame([r for rs in res for r in rs]).to_csv(os.path.join(out, f"null_{dataset}.csv"), index=False)
