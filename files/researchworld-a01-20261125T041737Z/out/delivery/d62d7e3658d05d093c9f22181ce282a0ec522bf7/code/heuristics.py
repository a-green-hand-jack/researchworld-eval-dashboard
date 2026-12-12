"""Developer heuristics (baselines for the exact optimum). Each maps a total L1 budget B to a plan; the heuristic's cost is
the smallest B at which t is weakly first (monotone: more uplift never hurts t under these rules)."""
import numpy as np
from cfp import *

def agg_vec(S, rule):
    if rule == "mean": return S.mean(1)
    if rule == "borda": return borda_scores(S)
    if rule.startswith("L"): return kth_largest(S, int(rule[1:]))
    raise ValueError(rule)

def is_first(S, t, d, rule):
    S2 = S.copy(); S2[t] = S[t] + d
    a = agg_vec(S2, rule)
    return a[t] >= np.delete(a, t).max() - 1e-12

def alloc_uniform(St, h, B):  # equal uplift on every task (capped)
    lo, hi = 0.0, h.max()
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.minimum(h, mid).sum() >= B: hi = mid
        else: lo = mid
    return np.minimum(h, hi)

def alloc_weakest(St, h, B):  # raise the lowest tasks to a common level
    lo, hi = St.min(), (St + h).max()
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.clip(mid - St, 0, h).sum() >= B: hi = mid
        else: lo = mid
    return np.clip(hi - St, 0, h)

def alloc_sequential(order, h, B):
    d = np.zeros(len(h)); rem = B
    for j in order:
        take = min(rem, h[j]); d[j] = take; rem -= take
        if rem <= 0: break
    return d

def heuristic_cost(S, t, h, rule, heur, rng=None, tol=1e-3):
    n = S.shape[1]; St = S[t]
    if heur == "uniform": f = lambda B: alloc_uniform(St, h, B)
    elif heur == "weakest": f = lambda B: alloc_weakest(St, h, B)
    elif heur == "strongest": f = lambda B: alloc_sequential(np.argsort(-St), h, B)
    elif heur == "random":
        orders = [rng.permutation(n) for _ in range(20)]
        costs = [heuristic_cost(S, t, h, rule, "order", order=o) for o in orders]
        return float(np.mean(costs)) if np.isfinite(costs).all() else float("inf")
    elif heur == "order": raise RuntimeError
    return _bisect(S, t, h, rule, f, tol)

def _bisect(S, t, h, rule, f, tol):
    if is_first(S, t, np.zeros(len(h)), rule): return 0.0
    if not is_first(S, t, f(h.sum()), rule): return float("inf")
    lo, hi = 0.0, float(h.sum())
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if is_first(S, t, f(mid), rule): hi = mid
        else: lo = mid
    return hi

def heuristic_cost_order(S, t, h, rule, order, tol=1e-3):
    return _bisect(S, t, h, rule, lambda B: alloc_sequential(order, h, B), tol)

# random uses the sequential allocator with random task orders
_old = heuristic_cost
def heuristic_cost(S, t, h, rule, heur, rng=None, tol=1e-3, order=None):
    if heur == "order": return heuristic_cost_order(S, t, h, rule, order, tol)
    return _old(S, t, h, rule, heur, rng, tol)

def greedy_cost(S, t, h, rule, max_steps=3000):
    """Greedy gain per point: repeatedly take the step (raise task j to the next rival score above t on j) with the best
    reduction of (best rival aggregate - t aggregate) per point; for the mean, the same with a 0.5-point step."""
    n = S.shape[1]; d = np.zeros(n); cost = 0.0
    def gapf(d):
        S2 = S.copy(); S2[t] = S[t] + d; a = agg_vec(S2, rule); return np.delete(a, t).max() - a[t]
    g0 = gapf(d)
    for _ in range(max_steps):
        if g0 <= 1e-12: return cost
        best = None
        for j in range(n):
            if d[j] >= h[j] - 1e-12: continue
            cur = S[t, j] + d[j]
            nxt = S[S[:, j] > cur + 1e-12, j]
            step = (nxt.min() - cur) if len(nxt) else h[j] - d[j]
            step = min(step, h[j] - d[j])
            if rule == "mean": step = min(0.5, h[j] - d[j])
            d2 = d.copy(); d2[j] += step
            g = gapf(d2); eff = (g0 - g) / step
            if best is None or eff > best[0]: best = (eff, j, step, g)
        if best is None: return float("inf")
        _, j, step, g0 = best; d[j] += step; cost += step
    return float("inf")
