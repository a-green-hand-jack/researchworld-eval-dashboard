"""E5: dependence on the number of tasks m.  Random subsets of the 57 HELM-MMLU subjects (seeded);
for each subset the targets at leaderboard positions 2..10 (1-based) under every rule.
Usage: python run_scaling.py OUTDIR [NPROC] [DRAWS]"""
import sys, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from exp_common import *
from data import load

out = sys.argv[1]; nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 4
DRAWS = int(sys.argv[3]) if len(sys.argv) > 3 else 20
D = load("helm"); S0 = D["S"]
MS = [3, 5, 9, 15, 25, 40]

def work(a):
    m, d = a
    rng = np.random.default_rng(1000 * m + d)
    cols = np.sort(rng.choice(S0.shape[1], m, replace=False))
    S = S0[:, cols]
    rows = costs_for_positions(S, rule_set(S), positions=range(1, 10), cap=100.0, time_limit=20)
    for r in rows: r.update(m=m, draw=d)
    return rows

if __name__ == "__main__":
    jobs = [(m, d) for m in MS for d in range(DRAWS)]
    with Pool(nproc) as p: res = p.map(work, jobs, chunksize=1)
    os.makedirs(out, exist_ok=True)
    pd.DataFrame([r for rs in res for r in rs]).to_csv(os.path.join(out, "scaling_helm.csv"), index=False)
