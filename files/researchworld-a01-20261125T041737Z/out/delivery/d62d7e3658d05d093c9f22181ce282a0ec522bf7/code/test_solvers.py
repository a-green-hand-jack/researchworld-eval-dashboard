"""Known-answer and brute-force validation of code/cfp.py. Run: python3 code/test_solvers.py | tee results/solver_validation.txt"""
import sys, itertools, time
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from cfp import *

rng = np.random.default_rng(0)

def agg_borda(S): return borda_scores(S)

def brute_borda(S, t, c, h, K=None):
    M, n = S.shape
    B = borda_scores(S)
    best = INF
    ab = []
    for j in range(n):
        idx = [r for r in range(M) if r != t and S[r, j] >= S[t, j] and S[r, j] - S[t, j] <= h[j] + 1e-12]
        ab.append(sorted(idx, key=lambda r: S[r, j]))
    for ls in itertools.product(*[range(len(a) + 1) for a in ab]):
        d = np.zeros(n)
        for j, l in enumerate(ls):
            if l: d[j] = S[ab[j][l - 1], j] - S[t, j]
        # touched tasks: those with positive delta (tied passes are epsilon moves)
        if K is not None and (d > 0).sum() > K: continue
        S2 = S.copy(); S2[t] = S[t] + d
        # infimum convention: reaching a rival's score counts as passing it -> nudge by eps
        S2[t] = S2[t] + np.where(d > 0, 1e-9, 0)
        # tied-at-start rivals passed for free where l covers them
        for j, l in enumerate(ls):
            if l and d[j] == 0: S2[t, j] += 1e-9
        Bn = borda_scores(S2)
        if Bn[t] >= Bn.max() - 1e-12:
            best = min(best, float(c @ d))
    return best

nbad = 0; ninst = 0
for trial in range(300):
    M = int(rng.integers(4, 8)); n = int(rng.integers(2, 5))
    if trial % 2: S = rng.integers(0, 6, (M, n)).astype(float) / 5  # discrete -> ties
    else: S = rng.random((M, n))
    c = rng.uniform(0.5, 2, n) if trial % 3 == 0 else np.ones(n)
    h = rng.uniform(0.2, 1.0, n) if trial % 4 == 0 else np.full(n, 10.0)
    B = borda_scores(S)
    t = int(np.argsort(B)[-int(rng.integers(2, min(M, 4) + 1))])
    K = int(rng.integers(1, n + 1)) if trial % 5 == 0 else None
    bf = brute_borda(S, t, c, h, K)
    cost, d, info = borda_cfp(S, t, c, h, K)
    ninst += 1
    if not ((bf == INF and cost == INF) or abs(bf - cost) < 1e-7):
        nbad += 1; print("BORDA MISMATCH", trial, bf, cost)
print(f"borda: {ninst} instances (half with ties, some caps/K/z-costs), mismatches {nbad}")

# linear: brute force via vertex enumeration (LP) with caps; K via subset enumeration
from scipy.optimize import linprog
nbad = 0
for trial in range(200):
    M = int(rng.integers(3, 8)); n = int(rng.integers(2, 6))
    S = rng.random((M, n)); w = rng.uniform(0.5, 2, n) if trial % 2 else np.ones(n) / n
    c = rng.uniform(0.5, 2, n); h = rng.uniform(0.1, 1, n)
    t = int(rng.integers(0, M)); K = int(rng.integers(1, n + 1)) if trial % 3 == 0 else None
    cost, d = linear_cfp(S, t, w, c, h, K)
    sc = S @ w; G = max(0, np.delete(sc, t).max() - sc[t])
    best = INF
    for sub in itertools.chain.from_iterable(itertools.combinations(range(n), k) for k in range(1, (K or n) + 1)):
        sub = list(sub)
        r = linprog(c[sub], A_ub=-w[sub][None], b_ub=[-G], bounds=[(0, h[j]) for j in sub])
        if r.status == 0: best = min(best, r.fun)
    if G == 0: best = 0.0
    if not ((best == INF and cost == INF) or abs(best - cost) < 1e-7): nbad += 1; print("LIN MISMATCH", trial, best, cost)
print("linear: 200 instances, mismatches", nbad)
# closed form: uncapped mean, uniform cost: n * g
S = rng.random((10, 6)); t = 3; g = (S.mean(1)[np.arange(10) != t].max() - S[t].mean()); g = max(g, 0)
assert abs(linear_cfp(S, t, np.ones(6) / 6, np.ones(6), np.full(6, 9.0))[0] - 6 * g) < 1e-9
print("mean closed form n*g ok")

# L_k brute force
nbad = 0
for trial in range(200):
    M = int(rng.integers(3, 8)); n = int(rng.integers(2, 6)); k = int(rng.integers(1, n + 1))
    S = rng.random((M, n)); c = rng.uniform(0.5, 2, n); h = rng.uniform(0.1, 1.2, n); t = int(rng.integers(0, M))
    K = int(rng.integers(1, n + 1)) if trial % 3 == 0 else None
    cost, d = lk_cfp(S, t, k, c, h, K)
    # brute force: grid over subsets of tasks to raise to theta
    theta = kth_largest(np.delete(S, t, 0), k).max()
    best = INF
    for sub in itertools.chain.from_iterable(itertools.combinations(range(n), r) for r in range(0, n + 1)):
        d2 = np.zeros(n)
        ok = True
        for j in sub:
            g = max(theta - S[t, j], 0)
            if g > h[j] + 1e-12: ok = False
            d2[j] = g
        if not ok or (d2 > 0).sum() > (K or n): continue
        S2 = S.copy(); S2[t] += d2
        if kth_largest(S2[t:t + 1], k)[0] >= theta - 1e-12: best = min(best, float(c @ d2))
    if not ((best == INF and cost == INF) or abs(best - cost) < 1e-9): nbad += 1; print("LK MISMATCH", trial, best, cost)
print("L_k: 200 instances, mismatches", nbad)

# power mean p>1 vs dense random/projected search on small instances (upper bound check + near-equality)
nbad = 0; worst = 0
for trial in range(40):
    M = int(rng.integers(3, 6)); n = int(rng.integers(2, 4)); p = float(rng.choice([1.5, 2, 3]))
    S = rng.random((M, n)) * 0.6 + 0.2; h = rng.uniform(0.1, 0.5, n); t = int(rng.integers(0, M))
    cost, d = power_cfp(S, t, p, h, grid=0.002)
    theta = power_mean(np.delete(S, t, 0), p).max()
    # brute force: dense grid over delta (n<=3)
    g = np.linspace(0, 1, 101)
    best = INF
    grids = [np.linspace(0, h[j], 101) for j in range(n)]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), -1).reshape(-1, n)
    ok = power_mean(S[t] + mesh, p) >= theta - 1e-12
    if ok.any(): best = mesh[ok].sum(1).min()
    if power_mean(S[t], p) >= theta: best = 0.0
    if best == INF and cost == INF: continue
    if cost > best + 0.5 * (h.max() / 100) * n + 0.01 or cost < best - 0.02 * n * h.max() - 0.011: nbad += 1; print("POW", trial, best, cost)
    worst = max(worst, abs(cost - best))
    if d is not None: assert power_mean(S[t] + d, p) >= theta - 1e-6
print("power: 40 instances vs 101^n grid, mismatches", nbad, "max |diff|", round(worst, 4))

# power mean 0<p<1 (water-filling) vs dense grid
nbad = 0
for trial in range(40):
    M = int(rng.integers(3, 6)); n = int(rng.integers(2, 4)); p = float(rng.choice([0.25, 0.5, 0.8]))
    S = rng.random((M, n)) * 0.6 + 0.2; h = rng.uniform(0.1, 0.5, n); tt = int(rng.integers(0, M))
    cost, d = power_low_cfp(S, tt, p, h)
    theta = power_mean(np.delete(S, tt, 0), p).max()
    grids = [np.linspace(0, h[j], 101) for j in range(n)]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), -1).reshape(-1, n)
    ok = power_mean(S[tt] + mesh, p) >= theta - 1e-12
    best = mesh[ok].sum(1).min() if ok.any() else INF
    if power_mean(S[tt], p) >= theta: best = 0.0
    if best == INF and cost == INF: continue
    if cost > best + 1e-9 or cost < best - 0.05 * n * h.max(): nbad += 1; print("POWLOW", trial, best, cost)
print("power 0<p<1 water-filling: 40 instances vs 101^n grid, mismatches", nbad)
