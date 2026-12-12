"""Exact minimum-investment solvers.

Setting: S is an M x n score matrix in points, m the target row, U[t] the ceiling the target can reach on task t
(U[t] >= S[m, t]). The target may raise S[m, t] to any value in [S[m, t], U[t]]; rivals are fixed. The target wins
if its rule score is >= every rival's. Investment cost of lifting task t by x > 0 points is lam + x**p
(p >= 1 convex curve, lam fixed set-up cost per targeted task); 'breadth' = number of tasks lifted, 'volume' = sum x.

Every solver returns a Plan; `feasible` is False when even lifting every task to its ceiling does not win.
"""
from dataclasses import dataclass, field
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix, csr_matrix

from .rules import EPS, is_os, os_rank, rule_scores, zweights

TOL = 1e-9


@dataclass
class Plan:
    feasible: bool
    k: int = 0
    volume: float = 0.0
    cost: float = 0.0
    x: np.ndarray = field(default=None, repr=False)
    status: str = "ok"
    y: np.ndarray = field(default=None, repr=False)  # target's new scores (exact levels), when given


def ceilings(S, m, delta=1.0, cap=100.0):
    """Ceiling per task: best rival score + delta points, capped at the scale maximum, never below the target's score."""
    best = np.delete(S, m, axis=0).max(axis=0)
    return np.maximum(np.minimum(best + delta, cap), S[m])


def _plan(x, p, lam):
    x = np.maximum(x, 0.0)
    nz = x > TOL
    return Plan(True, int(nz.sum()), float(x.sum()), float((lam + x[nz] ** p).sum()), x)


def _fail(n, status="infeasible"):
    return Plan(False, x=np.zeros(n), status=status)


# ---------------------------------------------------------------- weighted sums (mean, zmean)
def _waterfill(w, h, D, p):
    """min sum x^p  s.t. sum w x = D, 0 <= x <= h  (p > 1), by bisection on the multiplier."""
    if p == 1:
        order = np.argsort(-w, kind="stable")
        x = np.zeros_like(h)
        rem = D
        for t in order:
            if rem <= TOL:
                break
            x[t] = min(h[t], rem / w[t])
            rem -= w[t] * x[t]
        return x
    e = 1.0 / (p - 1.0)
    f = lambda nu: np.minimum(h, (nu * w) ** e)
    lo, hi = 0.0, 1.0
    while (w * f(hi)).sum() < D:
        hi *= 2.0
        if hi > 1e30:
            break
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (w * f(mid)).sum() < D:
            lo = mid
        else:
            hi = mid
    return f(hi)


def solve_weighted(S, m, w, U, objective="cost", p=1.0, lam=0.0):
    M, n = S.shape
    h = U - S[m]
    val = S @ w
    D = np.delete(val, m).max() - val[m]
    if D <= TOL:
        return Plan(True, 0, 0.0, 0.0, np.zeros(n))
    cap = w * h
    if cap.sum() < D - 1e-9:
        return _fail(n)
    equal = np.allclose(w, w[0])
    if objective == "breadth":
        order = np.argsort(-cap, kind="stable")
        x, rem = np.zeros(n), D
        for t in order:
            if rem <= TOL:
                break
            take = min(cap[t], rem)
            x[t] = take / w[t]
            rem -= take
        return _plan(x, p, lam)
    if objective == "volume":
        return _plan(_waterfill(w, h, D, 1.0), p, lam)
    # general cost
    if lam == 0.0:
        return _plan(_waterfill(w, h, D, p), p, lam)
    if not equal:
        raise NotImplementedError("fixed set-up cost with unequal weights")
    order = np.argsort(-h, kind="stable")
    best = None
    csum = np.cumsum(h[order]) * w[0]
    kmin = int(np.searchsorted(csum, D - 1e-12) + 1)
    for k in range(kmin, n + 1):
        T = order[:k]
        x = np.zeros(n)
        x[T] = _waterfill(w[T], h[T], D, p)
        pl = _plan(x, p, lam)
        if best is None or pl.cost < best.cost - 1e-12:
            best = pl
    return best


# ---------------------------------------------------------------- order statistics (min, median, quantiles, max)
def solve_os(S, m, rule, U, objective="cost", p=1.0, lam=0.0):
    M, n = S.shape
    r = os_rank(rule, n)
    srt = np.sort(S, axis=1)[:, r - 1]
    theta = np.delete(srt, m).max()
    s = S[m]
    c0 = int((s >= theta - TOL).sum())
    q = max(0, n - r + 1 - c0)
    if q == 0:
        return Plan(True, 0, 0.0, 0.0, np.zeros(n))
    cand = np.where((s < theta - TOL) & (U >= theta - TOL))[0]
    if len(cand) < q:
        return _fail(n)
    gap = theta - s[cand]
    k = lam + gap ** p if objective == "cost" else gap
    pick = cand[np.argsort(k, kind="stable")[:q]]
    x = np.zeros(n)
    x[pick] = theta - s[pick]
    return _plan(x, p, lam)


# ---------------------------------------------------------------- rank-based rules (exact MILP over rank levels)
def pareto_rivals(S, m):
    """Rivals not weakly dominated by another rival (equal rows keep the lowest index)."""
    idx = [j for j in range(S.shape[0]) if j != m]
    R = S[idx]
    keep = []
    for a in range(len(idx)):
        ge = (R >= R[a]).all(axis=1)
        gt = (R > R[a]).any(axis=1)
        dom = ge & (gt | (np.arange(len(idx)) < a))
        dom[a] = False
        if not dom.any():
            keep.append(idx[a])
    return keep


def _levels(S, m, t, U):
    s = S[m, t]
    others = np.delete(S[:, t], m)
    vals = np.unique(others[(others > s + TOL) & (others <= U[t] + TOL)])
    lv = [s]
    if (np.abs(others - s) <= TOL).any() and s + EPS <= U[t] + TOL:
        lv.append(s + EPS)  # beat the rivals that tie with the target's current score
    for v in vals:
        lv.append(v)
        if v + EPS <= U[t] + TOL:
            lv.append(v + EPS)
    return np.array(lv)


def solve_rank(S, m, rule, U, objective="cost", p=1.0, lam=0.0, time_limit=300.0, max_breadth=None):
    M, n = S.shape
    s = S[m]
    others = [j for j in range(M) if j != m]
    levels = [_levels(S, m, t, U) for t in range(n)]
    offs = np.cumsum([0] + [len(l) for l in levels])
    nz = int(offs[-1])
    nbin = 0
    if rule == "copeland":
        nbin = 2 * len(others)
    nv = nz + nbin
    # per-level cost
    cost = np.zeros(nv)
    for t in range(n):
        x = levels[t] - s[t]
        c = np.where(x > TOL, lam + np.maximum(x, 0) ** p, 0.0)
        if objective == "breadth":
            c = (x > TOL).astype(float)
        elif objective == "volume":
            c = np.maximum(x, 0.0)
        cost[offs[t]:offs[t + 1]] = c
    rows, lo, hi = [], [], []
    A = lil_matrix((n + 3 * (M + 1), nv))
    r = 0
    for t in range(n):  # exactly one level per task
        A[r, offs[t]:offs[t + 1]] = 1.0
        lo.append(1.0); hi.append(1.0); r += 1
    others_arr = np.array(others)

    if rule == "borda":
        front = pareto_rivals(S, m)
        # target gain b[t][l]; rival j credit vs target q[j][t][l]
        b = [np.array([(S[others_arr, t] < y).sum() + 0.5 * (S[others_arr, t] == y).sum() for y in levels[t]]) for t in range(n)]
        from .rules import pair_credit
        C = pair_credit(S)
        for j in front:
            Rj = C[j].sum() - C[j, m].sum()  # j's credit against all others except the target
            for t in range(n):
                q = (S[j, t] > levels[t]).astype(float) + 0.5 * (S[j, t] == levels[t])
                A[r, offs[t]:offs[t + 1]] = b[t] - q
            lo.append(Rj); hi.append(np.inf); r += 1
    elif rule == "plurality":
        top = np.delete(S, m, axis=0).max(axis=0)
        topidx = [[j for j in others if S[j, t] == top[t]] for t in range(n)]
        # target credit and rival credit per level
        def cm(t, y):
            c = len(topidx[t])
            return 1.0 if y > top[t] + TOL else (1.0 / (c + 1) if abs(y - top[t]) <= TOL else 0.0)
        def cj(t, y):
            c = len(topidx[t])
            return 0.0 if y > top[t] + TOL else (1.0 / (c + 1) if abs(y - top[t]) <= TOL else 1.0 / c)
        rivals = sorted({j for t in range(n) for j in topidx[t]})
        for j in rivals:
            for t in range(n):
                coef = np.array([cm(t, y) - (cj(t, y) if j in topidx[t] else 0.0) for y in levels[t]])
                A[r, offs[t]:offs[t + 1]] = coef
            lo.append(0.0); hi.append(np.inf); r += 1
    elif rule == "copeland":
        from .rules import pair_credit
        C = pair_credit(S)
        # pairwise outcome of rivals among themselves (excluding m)
        Cw = C.sum(axis=2)
        pw = (Cw > n / 2).astype(float) + 0.5 * (Cw == n / 2)
        np.fill_diagonal(pw, 0.0)
        pos = {j: i for i, j in enumerate(others)}
        for j in others:  # c_k: twice target's task credit against k
            i = pos[j]
            for t in range(n):
                y = levels[t]
                ck = 2.0 * (S[j, t] < y) + 1.0 * (S[j, t] == y)
                A[r, offs[t]:offs[t + 1]] = -ck
            # n*a_k - c_k <= 0   and (n+1)*b_k - c_k <= 0
            A[r, nz + 2 * i] = n; lo.append(-np.inf); hi.append(0.0); r += 1
            for t in range(n):
                y = levels[t]
                ck = 2.0 * (S[j, t] < y) + 1.0 * (S[j, t] == y)
                A[r, offs[t]:offs[t + 1]] = -ck
            A[r, nz + 2 * i + 1] = n + 1; lo.append(-np.inf); hi.append(0.0); r += 1
        front = pareto_rivals(S, m)
        for j in front:
            i = pos[j]
            # copeland(m) - copeland(j) >= 0 ; copeland(m)=sum_k (a_k+b_k)/2 ; copeland(j)=sum_{k!=m,j} pw[j,k] + (1 - o_j)
            for k in others:
                ik = pos[k]
                A[r, nz + 2 * ik] = 0.5; A[r, nz + 2 * ik + 1] = 0.5
            A[r, nz + 2 * i] = 0.5 + 0.5; A[r, nz + 2 * i + 1] = 0.5 + 0.5
            Rj = pw[j].sum() - pw[j, m]
            lo.append(Rj + 1.0); hi.append(np.inf); r += 1
    else:
        raise ValueError(rule)

    A = csr_matrix(A[:r])
    cons = [LinearConstraint(A, np.array(lo), np.array(hi))]
    if max_breadth is not None:
        B = lil_matrix((1, nv))
        for t in range(n):
            B[0, offs[t]] = 1.0  # level 0 is the original level
        cons.append(LinearConstraint(csr_matrix(B), n - max_breadth, np.inf))
    res = milp(cost, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={"time_limit": time_limit, "mip_rel_gap": 0.0, "presolve": True})
    if res.status == 2:
        return _fail(n)
    if res.x is None:
        return _fail(n, status=f"milp_status_{res.status}")
    z = np.round(res.x[:nz]).astype(int)
    x = np.zeros(n)
    for t in range(n):
        li = int(np.argmax(z[offs[t]:offs[t + 1]]))
        x[t] = levels[t][li] - s[t]
    # report the realised plan; the lift is exact up to EPS strictness
    x = np.where(x > TOL, x, 0.0)
    pl = _plan(x, p, lam)
    y = s.copy()
    for t in range(n):
        if x[t] > 0:
            y[t] = levels[t][int(np.argmax(z[offs[t]:offs[t + 1]]))]
    pl.y = y
    if res.status != 0:
        pl.status = f"milp_status_{res.status}"
    return pl


# ---------------------------------------------------------------- dispatcher
def solve(S, m, rule, U, objective="cost", p=1.0, lam=0.0, w=None, **kw):
    if rule == "mean":
        return solve_weighted(S, m, np.ones(S.shape[1]), U, objective, p, lam)
    if rule == "zmean":
        return solve_weighted(S, m, zweights(S) if w is None else w, U, objective, p, lam)
    if is_os(rule):
        return solve_os(S, m, rule, U, objective, p, lam)
    return solve_rank(S, m, rule, U, objective, p, lam, **kw)


def apply_plan(S, m, plan):
    """Board with the target's scores lifted by the plan (strict beats realised by EPS already in the plan)."""
    S2 = S.copy()
    S2[m] = plan.y if plan.y is not None else S2[m] + plan.x
    return S2
