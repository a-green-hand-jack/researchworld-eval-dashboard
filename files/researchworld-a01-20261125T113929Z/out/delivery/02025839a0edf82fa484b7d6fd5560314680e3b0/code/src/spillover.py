"""Spillover (H5): investing delta_j in task j's data lifts task k by B[k,j]*delta_j (empirical coupling, src/plausibility.coupling).
Effective scores x = s + B delta. Cost is still sum (delta_j/sigma_j)^gamma, score space, rival scores fixed, r=1.
  mean (wm / uniform): exact, closed form with effective weights w~_j = sum_k w_k B[k,j] (water-filling).
  k-th largest rules: MILP over 'which k tasks exceed the threshold' with a tangent (epigraph) cost; lower bound = MILP value,
      upper bound = exact cost of the MILP's delta (feasible), gap reported.
  Borda / Copeland: upper bound only: uncoupled optimum x* is reached at least cost by min cost(delta) s.t. B delta >= x* - s
      (spillover can only help). The true coupled optimum is <= this value; the reported drop is therefore a lower bound on the true drop.
Ceilings: (a) u=1; x is not clipped (thresholds < 1 so clipping never affects the achieved rank of the k-th largest or the mean needed lift
except through delta > headroom, which is excluded by delta_j <= 1 - s_j)."""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds, linprog, minimize
from scipy.sparse import lil_matrix, csr_matrix

from . import solvers as V


def _cost_of(inst, d):
    return float(np.sum((d / inst.sigma) ** inst.gamma))


def _init_points(inst, nseg=10):
    cap = np.maximum(inst.u - inst.s, 1e-9)
    return [list(cap[j] * np.geomspace(1e-3, 1.0, nseg)) for j in range(inst.n)]


def _build(inst, B, pts, kind, k=None, w=None, m=None):
    """MILP/LP: vars d (n), c (n), aux (n): z binary (kth) or y effective clipped score (mean)."""
    n, s = inst.n, inst.s
    g = inst.gamma
    cap = inst.u - s
    rows = []   # (coef dict, lo, hi)
    for j in range(n):
        for d0 in pts[j]:
            z = d0 / inst.sigma[j]
            if g == 1:
                a, b = 1.0 / inst.sigma[j], 0.0
            else:
                a = g * z ** (g - 1) / inst.sigma[j]; b = z ** g - a * d0
            rows.append(({n + j: 1.0, j: -a}, b, np.inf))
    if kind == "kth":
        for kk in range(n):
            need = m - s[kk]
            if need <= 0:
                continue
            c = {j: B[kk, j] for j in range(n)}; c[2 * n + kk] = -need
            rows.append((c, 0.0, np.inf))
        rows.append(({2 * n + kk: 1.0 for kk in range(n)}, k, np.inf))
        lb = np.zeros(3 * n); ub = np.r_[cap, np.full(n, np.inf), np.ones(n)]
        for kk in range(n):
            if s[kk] > m:
                lb[2 * n + kk] = 1
        integ = np.r_[np.zeros(2 * n), np.ones(n)]
    else:   # mean with clipping: y_k <= s_k + (B d)_k, y_k <= 1, sum w_k y_k >= m
        for kk in range(n):
            c = {j: -B[kk, j] for j in range(n)}; c[2 * n + kk] = 1.0
            rows.append((c, -np.inf, s[kk]))
        rows.append(({2 * n + kk: w[kk] for kk in range(n)}, m, np.inf))
        lb = np.r_[np.zeros(2 * n), s]; ub = np.r_[cap, np.full(n, np.inf), np.ones(n)]
        integ = np.zeros(3 * n)
    A = lil_matrix((len(rows), 3 * n)); lo = []; hi = []
    for r, (c, l, h) in enumerate(rows):
        for jj, v in c.items():
            A[r, jj] = v
        lo.append(l); hi.append(h)
    return csr_matrix(A), np.array(lo), np.array(hi), lb, ub, integ


def _cutting_plane(inst, B, kind, k=None, w=None, m=None, rounds=12, tol=2e-3, time_limit=120):
    n = inst.n
    pts = _init_points(inst)
    cvec = np.r_[np.zeros(n), np.ones(n), np.zeros(n)]
    best = None
    for _ in range(rounds):
        A, lo, hi, lb, ub, integ = _build(inst, B, pts, kind, k, w, m)
        res = milp(cvec, constraints=LinearConstraint(A, lo, hi), integrality=integ, bounds=Bounds(lb, ub),
                   options=dict(time_limit=time_limit, mip_rel_gap=1e-7))
        if res.x is None:
            return dict(cost=np.inf, lo=np.inf, delta=np.zeros(n))
        d = res.x[:n]; lbv = float(res.fun); ubv = _cost_of(inst, d)
        best = dict(cost=ubv, lo=lbv, delta=d)
        if ubv - lbv <= tol * max(ubv, 1e-12) + 1e-12:
            break
        for j in range(n):
            if d[j] > 1e-12:
                pts[j].append(float(d[j]))
    return best


SAFETY = (0.0, 3e-6, 3e-5)      # threshold offsets tried until the full re-ranking passes (LP feasibility tolerance ~1e-6)


def solve_mean_coupled(inst, B, w):
    m = inst.threshold(("wm", tuple(w)))
    if w @ inst.s >= m:
        return dict(cost=0.0, lo=0.0, delta=np.zeros(inst.n))
    for off in SAFETY:
        res = _cutting_plane(inst, B, "mean", w=np.asarray(w), m=m + off)
        if not np.isfinite(res["cost"]) or verify_coupled(inst, B, ("wm", tuple(w)), res["delta"])[0]:
            break
    return res


def solve_kth_coupled(inst, B, k, time_limit=120):
    m = inst.threshold(("q", k))
    for off in SAFETY:
        res = _cutting_plane(inst, B, "kth", k=k, m=m + off, time_limit=time_limit)
        if not np.isfinite(res["cost"]) or verify_coupled(inst, B, ("q", k), res["delta"])[0]:
            break
    return res


def lift_to_cover(inst, B, xstar, tol=1e-9):
    """min cost delta >= 0 with B delta >= xstar - s on tasks where xstar > s (upper bound for ordinal rules)."""
    s = inst.s; n = inst.n
    need = np.maximum(xstar - s, 0.0)
    idx = np.where(need > 1e-12)[0]
    if len(idx) == 0:
        return dict(cost=0.0, lo=np.nan, delta=np.zeros(n))
    Bsub = B[idx]
    g, sg = inst.gamma, inst.sigma
    cap = inst.u - s
    if g == 1:
        r = linprog(1.0 / sg, A_ub=-Bsub, b_ub=-need[idx], bounds=list(zip(np.zeros(n), cap)), method="highs")
        if r.status != 0:
            return dict(cost=np.inf, lo=np.nan, delta=np.zeros(n))
        d = r.x
    else:
        f = lambda d: np.sum((d / sg) ** g)
        gr = lambda d: g * (d / sg) ** (g - 1) / sg
        d0 = np.minimum(cap, need.max() + 0 * s)
        cons = [dict(type="ineq", fun=lambda d: Bsub @ d - need[idx], jac=lambda d: Bsub)]
        r = minimize(f, d0, jac=gr, bounds=list(zip(np.zeros(n), cap)), constraints=cons, method="SLSQP",
                     options=dict(maxiter=500, ftol=1e-12))
        d = np.maximum(r.x, 0)
        if np.min(Bsub @ d - need[idx]) < -1e-7:
            return dict(cost=np.inf, lo=np.nan, delta=d)
    return dict(cost=float(np.sum((d / sg) ** g)), lo=np.nan, delta=d)


def verify_coupled(inst, B, rule, d, eta=1e-7):
    """full re-ranking with effective scores x = s + B (d*(1)) plus eta slack on touched tasks."""
    from . import rules as R
    x = inst.s + B @ d
    x = np.where(x > inst.s + 1e-15, np.minimum(x + eta, 1.0 + 1e-6), x)
    S2 = inst.S.copy(); S2[inst.t] = x
    rk = R.rank_of(R.aggregate(S2, rule), inst.t)
    return rk <= inst.r, rk
