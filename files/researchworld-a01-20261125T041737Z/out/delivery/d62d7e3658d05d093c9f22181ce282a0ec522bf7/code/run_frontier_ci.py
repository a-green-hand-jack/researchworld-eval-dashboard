"""Breadth-depth frontier C(t;K) with binomial-noise bootstrap CI. Usage: run_frontier_ci.py {helm|oll} REPS OUT.csv
Targets: mean-rank 2,3,5,10,20 (HELM) / 2,5,10,20 (OLL); rules: mean, zmean (z cost), borda, max/median/min (points, ceiling caps)."""
import sys, numpy as np, pandas as pd
from run_grid import setup, targets_for
from load_data import *
from cfp import *
lb, reps, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
S0, names, _ = setup(lb, "all"); M, n = S0.shape
TG = [(r, t) for r, t in targets_for(lb, S0) if r in ((2, 3, 5, 10, 20) if lb == "helm" else (2, 5, 10, 20))]
Ks = [1, 2, 3, 5, 8, 12, 20, 30, 45, 57] if lb == "helm" else [1, 2, 3, 4, 5, 6]
if lb == "helm": NI = load_helm()["N"][0].astype(int); SL = np.ones(n)
else: NI = np.array([541, 6511, 1324, 1192, 756, 12032]); SL = np.array([1, 1.33366, 1, 1.31086, 1.25929, 1.11111]); RAW = load_oll()[['IFEval Raw','BBH Raw','MATH Lvl 5 Raw','GPQA Raw','MUSR Raw','MMLU-PRO Raw']].values
med = (n + 1) // 2 if n % 2 else n // 2 + 1
def frontier(S, t):
    rows = []; h = 100 - S[t]; sg = S.std(0); cz = 1 / sg; c1 = np.ones(n)
    for K in Ks:
        rows.append(("mean", "points", K, linear_cfp(S, t, np.ones(n) / n, c1, h, K=K)[0]))
        rows.append(("mean", "z", K, linear_cfp(S, t, np.ones(n) / n, cz, h, K=K)[0]))
        rows.append(("zmean", "z", K, linear_cfp(S, t, cz / n, cz, h, K=K)[0]))
        rows.append(("borda", "points", K, borda_cfp(S, t, c1, h, K=K, time_limit=30)[0]))
        rows.append(("borda", "z", K, borda_cfp(S, t, cz, h, K=K, time_limit=30)[0]))
        for nm, k in (("max", 1), ("median", med), ("min", n)):
            rows.append((nm, "points", K, lk_cfp(S, t, k, c1, h, K=K)[0]))
    return rows
res = []
for rep in range(reps + 1):  # rep 0 = unperturbed point estimate
    rng = np.random.default_rng(np.random.SeedSequence([20261125, 1 if lb == "helm" else 2, 7, rep]))
    if rep == 0: S = S0
    elif lb == "helm": S = 100 * rng.binomial(NI, S0 / 100) / NI
    else: S = np.clip(S0 + SL * 100 * (rng.binomial(NI, RAW) / NI - RAW), 0, 100)
    for r, t in TG:
        for rule, unit, K, c in frontier(S, t): res.append(dict(lb=lb, rep=rep, rank0=r, target=names[t], rule=rule, unit=unit, K=K, cost=c))
    print(rep, flush=True)
pd.DataFrame(res).to_csv(out, index=False)
