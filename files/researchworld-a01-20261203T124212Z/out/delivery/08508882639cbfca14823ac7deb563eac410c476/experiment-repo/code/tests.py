"""Cross-checks of the exact solvers against brute force on small random leaderboards.
Run: python tests.py [n_instances]   (about a minute)."""
import sys, itertools
import numpy as np
from scipy.optimize import minimize
from core import *

rng = np.random.default_rng(0)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 150

def brute(S, t, rule, cap, k=None):
    n, m = S.shape
    c = np.broadcast_to(np.asarray(cap, float), (m,))
    opts = []
    for j in range(m):
        pool = (S[np.arange(n) != t] if rule in ("min", "median") else S[np.arange(n) != t][:, [j]]).ravel()
        lv = sorted({v for v in pool if S[t, j] <= v <= c[j]})
        opts.append([None] + lv)
    best = (INF, None)
    for combo in itertools.product(*opts):
        cost = sum(L - S[t, j] for j, L in enumerate(combo) if L is not None)
        br = sum(L is not None for L in combo)
        if cost >= best[0] or (k is not None and br > k): continue
        lv = np.array([np.nan if L is None else L for L in combo])
        p = Plan(cost, lv)
        if is_first(apply_plan(S, t, p), t, rule):
            best = (cost, lv)
    return best[0]

bad = 0; checked = 0
for it in range(N):
    n, m = int(rng.integers(3, 7)), int(rng.integers(2, 5))
    if it % 2: S = rng.integers(0, 8, size=(n, m)).astype(float)       # tie-rich
    else: S = np.round(rng.uniform(0, 10, size=(n, m)), 1)
    cap = rng.choice([10.0, 12.0, 15.0]) if it % 3 else rng.uniform(6, 14, size=m)
    t = int(rng.integers(n))
    for rule in ["min", "median", "borda", "wins", "condorcet"]:
        for k in [None, 1, 2]:
            if rule in ("min", "median") and k is not None: continue
            p = solve(S, t, rule, cap=cap, k=k)
            b = brute(S, t, rule, cap, k)
            checked += 1
            ok = (np.isinf(b) and not p.feasible) or (p.feasible and abs(p.cost - b) < 1e-6)
            if p.feasible:
                v = verify(S, t, p, rule, cap=cap)
                if not v and bad < 2: print("VERIFY FAIL", rule, S.tolist(), t, cap, p.levels, p.cost, apply_plan(S, t, p)[t])
                ok &= v
            if not ok:
                bad += 1; print("MISMATCH", rule, k, "n,m", n, m, "milp", p.cost, "brute", b) if bad <= 5 else None
print(f"level-based rules: {checked} checks, {bad} mismatches")

# mean / weighted mean: compare closed form and MILP-with-k=m with a dense LP via scipy linprog
from scipy.optimize import linprog
bad2 = 0
for it in range(N):
    n, m = int(rng.integers(3, 8)), int(rng.integers(2, 7))
    S = rng.uniform(0, 100, size=(n, m)); w = rng.uniform(0.1, 2, size=m) if it % 2 else None
    cap = rng.choice([100.0, 105.0]) if it % 3 else rng.uniform(80, 120, size=m)
    t = int(rng.integers(n))
    ww = np.ones(m) if w is None else w
    F = S @ (ww / ww.sum()); gap = np.delete(F, t).max() - F[t]
    h = np.maximum(np.broadcast_to(cap, (m,)) - S[t], 0)
    if gap <= 0: continue
    r = linprog(np.ones(m), A_ub=[-(ww / ww.sum())], b_ub=[-gap], bounds=list(zip(np.zeros(m), h)))
    p = solve(S, t, "mean", cap=cap, w=w)
    p2 = solve(S, t, "mean", cap=cap, w=w, k=m)
    ok = (r.status == 2 and not p.feasible) or (r.status == 0 and abs(r.fun - p.cost) < 1e-6 and abs(p2.cost - p.cost) < 1e-6 and verify(S, t, p, "mean", w, cap))
    if not ok: bad2 += 1; print("MEAN MISMATCH", r.status, r.fun, p, p2)
    # breadth: min k with feasible
    kb = min_breadth(S, t, "mean", cap, w)
    for kk in range(1, m + 1):
        pk = solve(S, t, "mean", cap=cap, w=w, k=kk)
        if pk.feasible: assert kk == kb, (kk, kb); break
print("mean checks, mismatches:", bad2)

# geometric mean vs SLSQP (k=None), and the k-restricted plan vs exhaustive subsets (common cap)
bad3 = 0
for it in range(60):
    n, m = int(rng.integers(3, 6)), int(rng.integers(2, 6))
    S = rng.uniform(1, 60, size=(n, m)); cap = 100.0; t = int(rng.integers(n))
    Lg = np.log(S).sum(1); T = np.delete(Lg, t).max()
    if Lg[t] >= T: continue
    p = solve(S, t, "geo", cap=cap)
    f = lambda d: d.sum()
    cons = [{"type": "ineq", "fun": lambda d: np.log(S[t] + d).sum() - T}]
    r = minimize(f, np.full(m, 1.0), constraints=cons, bounds=[(0, cap - S[t, j]) for j in range(m)], method="SLSQP", options={"ftol": 1e-12, "maxiter": 500})
    ok = (not r.success or abs(r.fun - p.cost) < 1e-4 * max(1, p.cost)) and verify(S, t, p, "geo", cap=cap)
    for kk in range(1, m + 1):
        best = INF
        for sub in itertools.combinations(range(m), kk):
            mask = np.zeros(m, bool); mask[list(sub)] = True
            lo, hi = 0.0, cap
            val = lambda L: np.log(np.where(mask, np.minimum(cap, np.maximum(S[t], L)), S[t])).sum()
            if val(hi) < T: continue
            for _ in range(200):
                mid = (lo + hi) / 2
                if val(mid) >= T: hi = mid
                else: lo = mid
            best = min(best, (np.where(mask, np.minimum(cap, np.maximum(S[t], hi)), S[t]) - S[t]).sum())
        pk = solve(S, t, "geo", cap=cap, k=kk)
        if np.isinf(best) != (not pk.feasible) or (pk.feasible and abs(pk.cost - best) > 1e-6 * max(1, best)):
            ok = False; print("geo k mismatch", kk, best, pk)
    if not ok: bad3 += 1; print("GEO MISMATCH", r.fun, r.success, p, "verify", verify(S, t, p, "geo", cap=cap), S.tolist(), t)
print("geo checks, mismatches:", bad3)
