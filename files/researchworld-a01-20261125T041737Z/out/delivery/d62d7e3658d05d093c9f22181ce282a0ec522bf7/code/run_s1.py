"""S1: apply each observed OLL base->fine-tune uplift vector (all 6 tasks, negatives kept) x scale s to each top-50 target;
record the target's rank under each rule. Usage: run_s1.py OUT.csv"""
import sys, numpy as np, pandas as pd
from run_grid import setup, targets_for, oll_pair_uplifts
from load_data import *
from cfp import *
out = sys.argv[1]
S, names, _ = setup("oll", "all"); M, n = S.shape
U = oll_pair_uplifts(load_oll()); U = U[~np.isnan(U).any(1)]
rows = []
for r, t in targets_for("oll", S):
    if r > 50: continue
    for s in (0.5, 1.0, 2.0):
        for i, u in enumerate(U):
            S2 = S.copy(); S2[t] = np.clip(S[t] + s * u, 0, 100)
            aggs = {"mean": S2.mean(1), "borda": borda_scores(S2)}
            for k in (1, 4, 6): aggs[f"L{k}"] = kth_largest(S2, k)
            rec = dict(rank0=r, scale=s, pair=i)
            for k, a in aggs.items():
                a0 = a[t]; rec[f"rank_{k}"] = 1 + int((np.delete(a, t) > a0 + 1e-12).sum())
            rows.append(rec)
    print(r, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
