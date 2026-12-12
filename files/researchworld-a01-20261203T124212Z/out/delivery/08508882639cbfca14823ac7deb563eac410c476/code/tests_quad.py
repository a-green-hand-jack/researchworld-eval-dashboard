"""Cross-checks of the convex (squared) cost solvers: brute force over landing levels for the order-based rules,
SLSQP for the mean and the geometric mean.  Run: python tests_quad.py [n_instances]"""
import sys, itertools
import numpy as np
from scipy.optimize import minimize
from core import *

rng = np.random.default_rng(1)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 150

def brute(S, t, rule, cap):
    n, m = S.shape
    c = np.broadcast_to(np.asarray(cap, float), (m,))
    opts = []
    for j in range(m):
        pool = (S[np.arange(n) != t] if rule in ("min", "median") else S[np.arange(n) != t][:, [j]]).ravel()
        opts.append([None] + sorted({v for v in pool if S[t, j] <= v <= c[j]}))
    best = INF
    for combo in itertools.product(*opts):
        cost = sum((L - S[t, j]) ** 2 for j, L in enumerate(combo) if L is not None)
        if cost >= best: continue
        lv = np.array([np.nan if L is None else L for L in combo])
        if is_first(apply_plan(S, t, Plan(cost, lv)), t, rule): best = cost
    return best

bad = checked = 0
for it in range(N):
    n, m = int(rng.integers(3, 7)), int(rng.integers(2, 5))
    S = rng.integers(0, 8, size=(n, m)).astype(float) if it % 2 else np.round(rng.uniform(0, 10, size=(n, m)), 1)
    cap = rng.choice([10.0, 12.0, 15.0]) if it % 3 else rng.uniform(6, 14, size=m)
    t = int(rng.integers(n))
    for rule in ["min", "median", "borda", "wins", "condorcet"]:
        p = solve_quad(S, t, rule, cap=cap); b = brute(S, t, rule, cap); checked += 1
        ok = (np.isinf(b) and not p.feasible) or (p.feasible and abs(p.cost - b) < 1e-6)
        if p.feasible: ok &= verify(S, t, p, rule, cap=cap, cost_pow=2.0)
        if not ok: bad += 1; print("MISMATCH", rule, p.cost, b)
print(f"order-based rules, squared cost: {checked} checks, {bad} mismatches")

bad2 = c2 = 0
for it in range(N):
    n, m = int(rng.integers(3, 8)), int(rng.integers(2, 7))
    S = rng.uniform(1, 100, size=(n, m)); w = rng.uniform(0.1, 2, size=m) if it % 2 else None
    cap = rng.choice([100.0, 105.0]) if it % 3 else rng.uniform(80, 120, size=m)
    t = int(rng.integers(n)); ww = np.ones(m) if w is None else w; wn = ww / ww.sum()
    F = S @ wn; gap = np.delete(F, t).max() - F[t]
    if gap <= 0: continue
    h = np.maximum(np.broadcast_to(cap, (m,)) - S[t], 0)
    p = solve_quad(S, t, "mean", cap=cap, w=w); c2 += 1
    if wn @ h < gap: ok = not p.feasible
    else:
        r = minimize(lambda d: (d ** 2).sum(), np.full(m, 1.0), constraints=[{"type": "ineq", "fun": lambda d: wn @ d - gap}],
                     bounds=list(zip(np.zeros(m), h)), method="SLSQP", options={"ftol": 1e-13, "maxiter": 500})
        ok = abs(r.fun - p.cost) < 1e-5 * max(1, p.cost) and verify(S, t, p, "mean", w, cap, cost_pow=2.0)
    if not ok: bad2 += 1; print("MEAN MISMATCH", p.cost)
print(f"mean, squared cost: {c2} checks, {bad2} mismatches")

bad3 = c3 = 0
for it in range(80):
    n, m = int(rng.integers(3, 6)), int(rng.integers(2, 6))
    S = rng.uniform(1, 60, size=(n, m)); cap = 100.0; t = int(rng.integers(n))
    Lg = np.log(S).sum(1); T = np.delete(Lg, t).max()
    if Lg[t] >= T: continue
    p = solve_quad(S, t, "geo", cap=cap); c3 += 1
    r = minimize(lambda d: (d ** 2).sum(), np.full(m, 1.0), constraints=[{"type": "ineq", "fun": lambda d: np.log(S[t] + d).sum() - T}],
                 bounds=[(0, cap - S[t, j]) for j in range(m)], method="SLSQP", options={"ftol": 1e-13, "maxiter": 500})
    ok = (not r.success or abs(r.fun - p.cost) < 1e-4 * max(1, p.cost)) and verify(S, t, p, "geo", cap=cap, cost_pow=2.0)
    if not ok: bad3 += 1; print("GEO MISMATCH", r.fun, p.cost)
print(f"geo, squared cost: {c3} checks, {bad3} mismatches")
