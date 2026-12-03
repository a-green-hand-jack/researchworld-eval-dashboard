"""Brute-force check of the Borda pass-count lower bound (idea-review R2-1).

Instance: continuous scores (no ties), M models x n tasks, target t.
Plan: l_j = number of rivals passed on task j (the l_j nearest above t).
Weak first: for every rival r, B_r' <= B_t'.
Bound claimed: L = sum_j l_j >= max(gap_lead - n, gap_lead/2), gap_lead = B_lead - B_t.
Also reports L_min (min passes over feasible plans) and cost-optimal L.
"""
import itertools, sys
import numpy as np

def borda(S):
    M, n = S.shape
    return np.array([sum((S[x, j] > S[:, j]).sum() for j in range(n)) for x in range(M)])

def solve(S, t):
    M, n = S.shape
    B = borda(S)
    lead = int(np.argmax(np.where(np.arange(M) == t, -1, B)))
    above = []  # per task, rivals above t sorted ascending by score
    for j in range(n):
        idx = [r for r in range(M) if S[r, j] > S[t, j]]
        above.append(sorted(idx, key=lambda r: S[r, j]))
    best = None; Lmin = None
    for ls in itertools.product(*[range(len(a) + 1) for a in above]):
        passed = [set(above[j][:ls[j]]) for j in range(n)]
        Bn = B.astype(float).copy()
        Bn[t] += sum(ls)
        for j in range(n):
            for r in passed[j]:
                Bn[r] -= 1
        if all(Bn[r] <= Bn[t] for r in range(M) if r != t):
            L = sum(ls)
            cost = sum(S[above[j][ls[j] - 1], j] - S[t, j] for j in range(n) if ls[j])
            if Lmin is None or L < Lmin: Lmin = L
            if best is None or cost < best[0] - 1e-12: best = (cost, L)
    return B[lead] - B[t], Lmin, best, lead

rng = np.random.default_rng(0)
viol = 0; tight_gap = 0; tot = 0; stats = []
for trial in range(400):
    M = int(rng.integers(4, 8)); n = int(rng.integers(2, 5))
    S = rng.random((M, n))
    B = borda(S); t = int(np.argsort(B)[-int(rng.integers(2, min(M, 4)))])
    if B[t] == B.max(): continue
    gap, Lmin, best, lead = solve(S, t)
    if Lmin is None: continue
    bound = max(gap - n, gap / 2)
    tot += 1
    if Lmin < bound - 1e-9: viol += 1
    if gap > 2 * n: tight_gap += 1
    stats.append((gap, n, Lmin, best[1], bound, gap / 2))
print(f"instances {tot}, bound violations {viol}, instances with gap>2n: {tight_gap}")
a = np.array(stats)
print("mean Lmin - /2 bound:", (a[:, 2] - a[:, 5]).mean(), " mean Lmin - corrected bound:", (a[:, 2] - a[:, 4]).mean())
print("cost-optimal L >= Lmin always:", bool((a[:, 3] >= a[:, 2]).all()))
big = a[a[:, 0] > 2 * a[:, 1]]
if len(big): print("gap>2n cases: Lmin/gap-2 bound ratio", (big[:, 2] / big[:, 5]).mean(), " Lmin vs corrected", (big[:, 2] - big[:, 4]).mean(), "n=", len(big))
