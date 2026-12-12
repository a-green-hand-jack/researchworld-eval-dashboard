"""C8 spill-over: effort e_t (FTE) on task t moves every task: delta = A diag(g) e, A[t',t] = max(0, OLS slope of the lineage gain on t' against the gain on t), A[t,t] = 1.
LP for the mean and the min rule on Open LLM (targets ranked 2+, cap delta <= headroom).  python3 code/scripts/83_spillover.py OUTFILE.csv"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from calib import *; from scipy.optimize import linprog
B = load_oll(DATA + '/openllm/contents.parquet'); G = gains(B)[0]; g = positive_quantile(G, 50); m = B.m
A = np.eye(m)
for t in range(m):
    for u in range(m):
        if u != t: A[u, t] = max(0.0, np.cov(G[:, u], G[:, t])[0, 1] / G[:, t].var())
M = A * g[None, :]                                           # delta = M e
print(np.round(A, 2))
f = {r: rule_scores(B, r) for r in ('mean', 'min')}; rows = []
tt = np.arange(1, B.n); c0 = {r: solve_score_rule(B, r, tt, 'fte')[0] for r in f}
for r in ('mean', 'min'):
    tau = top_other(f[r])
    for p in tt:
        s = B.S[p]; h = B.U - s
        if f[r][p] >= tau[p]: continue
        if r == 'mean': Aub = np.vstack([-M.sum(0) / m, M]); bub = np.r_[-(tau[p] - s.mean()), h]
        else: Aub = np.vstack([-M, M]); bub = np.r_[s - tau[p], h]; bub[:m] = -(tau[p] - s)
        res = linprog(np.ones(m), A_ub=Aub, b_ub=bub, bounds=[(0, None)] * m, method='highs')
        rows.append(dict(target=int(p), rule=r, init_rank=int(p) + 1, cost_FTE_spill=res.fun if res.status == 0 else np.inf, cost_FTE_nospill=float(c0[r][p - 1]),
                         breadth_spill=int((res.x > 1e-9).sum()) if res.status == 0 else -1))
d = pd.DataFrame(rows); d.to_csv(sys.argv[1], index=False)
for r in ('mean', 'min'):
    x = d[d.rule == r]; q = x.cost_FTE_spill / x.cost_FTE_nospill
    print(r, 'median spill/nospill', q.median(), 'median cost spill', x.cost_FTE_spill.median(), 'nospill', x.cost_FTE_nospill.median())
a = d.pivot(index='target', columns='rule', values='cost_FTE_spill'); print('median min/mean with spill', (a['min'] / a['mean']).median())
