"""Brute-force check of the plurality and Copeland CFP solvers (cfp_ordinal.py) on small random integer instances.
Per task the target's uplift is 0 (exact) or the gap to some rival at or above it, plus epsilon (infimum of strict first); all combinations are enumerated.
Usage: ordinal_bound_check.py [N] ; writes results/ordinal_check.json"""
import sys, json, itertools, os
import numpy as np
from cfp_ordinal import *
rng = np.random.default_rng(20261125)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
EP = 1e-6
def brute(S, t, c, h, rule):
    M, n = S.shape
    opts = []
    for j in range(n):
        o = [(0.0, 0.0)]
        for r in range(M):
            if r != t and S[r, j] >= S[t, j]:
                d = S[r, j] - S[t, j]
                if d <= h[j] + 1e-12: o.append((d + EP, c[j] * d))
        opts.append(o)
    best = INF
    for combo in itertools.product(*opts):
        cost = sum(x[1] for x in combo)
        if cost >= best: continue
        S2 = S.astype(float).copy(); S2[t] += np.array([x[0] for x in combo])
        a = plurality_scores_eps(S2) if rule == "plurality" else copeland_scores(S2)
        if a[t] >= np.delete(a, t).max() - 1e-9: best = cost
    return best
out = {}
for rule, fn in (("plurality", plurality_cfp), ("copeland", copeland_cfp)):
    bad = 0; feas = 0; zero = 0; mx = 0.0
    for it in range(N):
        M = int(rng.integers(4, 9)); n = int(rng.integers(2, 5))
        S = rng.integers(0, 6, size=(M, n)).astype(float)
        t = int(rng.integers(0, M)); c = rng.choice([1.0, 0.5, 2.0], size=n); h = rng.choice([1.0, 2.0, 3.0, 5.0, 100.0], size=n)
        bf = brute(S, t, c, h, rule); cost, d, info = fn(S, t, c, h)
        ok = (np.isinf(bf) and np.isinf(cost)) or abs(bf - cost) < 1e-7
        feas += np.isfinite(bf); zero += (bf == 0)
        if not ok: bad += 1; print("MISMATCH", rule, S.tolist(), t, c, h, bf, cost)
        elif np.isfinite(cost):  # the returned plan must itself make t weakly first
            S2 = S.copy(); S2[t] += d + EP * (d > 0 ) * 0  # plan breakpoints; re-add epsilon on every moved or tied task
            S2 = S.copy(); S2[t] += d + EP * ((d > 0) | np.array([(np.delete(S[:, j], t) == S[t, j]).any() for j in range(n)]))
            a = plurality_scores_eps(S2) if rule == "plurality" else copeland_scores(S2)
            if a[t] < np.delete(a, t).max() - 1e-9: bad += 1; print("PLAN NOT FIRST", rule, S.tolist(), t, d)
    out[rule] = dict(instances=N, feasible=int(feas), zero_cost=int(zero), mismatches=bad); print(rule, out[rule])
json.dump(dict(seed=20261125, **out), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "ordinal_check.json"), "w"), indent=1)
