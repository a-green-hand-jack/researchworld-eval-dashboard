"""Heuristic baselines vs exact optimum (points cost, ceiling caps). Usage: run_heur.py {helm|oll} OUT.csv"""
import sys, numpy as np, pandas as pd
from run_grid import setup, targets_for
from heuristics import *
lb, out = sys.argv[1:3]
S, names, cf = setup(lb, "all"); n = S.shape[1]
rng = np.random.default_rng(20261125)
med = (n + 1) // 2 if n % 2 else n // 2 + 1
rows = []
for r, t in targets_for(lb, S):
    if r > 20: continue
    h = 100 - S[t]; c = np.ones(n)
    for rule in ("mean", "borda", f"L{med}"):
        if rule == "mean": opt = linear_cfp(S, t, np.ones(n) / n, c, h)[0]
        elif rule == "borda": opt = borda_cfp(S, t, c, h, time_limit=120)[0]
        else: opt = lk_cfp(S, t, med, c, h)[0]
        rec = dict(lb=lb, rank_mean=r, target=names[t], rule=rule, optimum=opt)
        for hn in ("uniform", "weakest", "strongest", "random"):
            rec[hn] = heuristic_cost(S, t, h, rule, hn, rng)
        rec["greedy"] = greedy_cost(S, t, h, rule, max_steps=1500 if lb == "helm" else 600)
        rows.append(rec); print(rec, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
