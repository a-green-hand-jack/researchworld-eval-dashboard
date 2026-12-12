"""Exact minimum-cost-to-first solvers for score-based rules (S0 reduction).

Setting.  S: (n, m) score matrix, ceilings U: (m,).  Target p raises its own row by delta >= 0 (delta_t <= cap_t, cap_t <= U_t - S[p,t]);
rivals fixed.  Cost is separable, linear: sum_t W[p,t] * delta_t  (W = cost per point of task t, unit-dependent).
By S0, p is (weakly, i.e. infimum of strictly) first under a monotone score rule f iff f(S[p]+delta) >= tau, tau = max_{r != p} f(S[r]).
All solvers are batched over targets: arrays have a leading target axis T.
Return (cost[T], delta[T,m]); cost = inf where infeasible (tau unreachable within caps).
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from itertools import combinations

INF = np.inf

# ---------------------------------------------------------------- rule values
def power_mean(X, rho):
    X = np.asarray(X, float)
    if np.isneginf(rho): return X.min(-1)
    if rho == 0:
        with np.errstate(divide='ignore'):
            return np.exp(np.log(X).mean(-1))
    with np.errstate(divide='ignore', invalid='ignore'):
        Xp = np.where(X > 0, X, 0.0) ** rho if rho > 0 else X.astype(float) ** rho
    return Xp.mean(-1) ** (1.0 / rho)

def trimmed_mean(X, k):
    """mean of the m-2k middle order statistics (k=0: mean; m=2k+1 or 2k+2: median)."""
    Xs = np.sort(X, -1); m = X.shape[-1]
    return Xs[..., k:m - k].mean(-1)

def median_k(m):  # trimming that gives the median
    return (m - 1) // 2

def top_other(f_vals):
    """tau[p] = max_{r != p} f[r] for all p, plus argmax rival."""
    n = len(f_vals); o = np.argsort(-f_vals, kind='stable')
    best, second = f_vals[o[0]], f_vals[o[1]]
    tau = np.where(np.arange(n) == o[0], second, best)
    return tau

# ---------------------------------------------------------------- linear rule (mean, z-scored mean): fractional knapsack
def solve_linear(s0, a, G, W, cap):
    """min sum W d  s.t. sum a_t d_t >= G, 0<=d<=cap.  s0 unused. a: (m,) or (T,m) > 0. G: (T,) required gain in a-weighted sum."""
    T, m = W.shape
    a = np.broadcast_to(a, (T, m))
    ratio = W / a                              # cost per unit of rule value
    # ties in cost-per-value are broken towards the task with more capacity (=> minimal breadth among cost-optimal solutions)
    rr = np.round(ratio / np.maximum(ratio.min(1, keepdims=True), 1e-300), 9)
    order = np.stack([np.lexsort((-(a[i] * cap[i]), rr[i])) for i in range(T)])
    r = np.take_along_axis(ratio, order, 1)
    val = np.take_along_axis(a * cap, order, 1)     # rule value obtainable from each task if fully used
    cs = np.cumsum(val, 1)
    need = np.maximum(G, 0.0)
    prev = cs - val
    use = np.clip(need[:, None] - prev, 0, val)      # rule value taken from each sorted task
    feasible = cs[:, -1] >= need - 1e-12
    cost = (use * r).sum(1)
    cost = np.where(feasible, cost, INF)
    ao = np.take_along_axis(a, order, 1)
    d_sorted = use / ao
    d = np.zeros_like(d_sorted); np.put_along_axis(d, order, d_sorted, 1)
    d[~feasible] = np.nan
    return cost, d

# ---------------------------------------------------------------- power mean rho<1 (concave): water-filling by bisection on the multiplier
def solve_concave_pm(s0, U, tau, rho, W, cap, iters=200):
    """min sum W d  s.t. sum_t g(s0+d)_t >= m g(tau), g=x^rho/rho (rho<1, rho!=0) or ln (rho=0)."""
    T, m = s0.shape
    lo = s0; hi = np.minimum(U[None, :], s0 + cap)
    if rho == 0:
        g = lambda x: np.log(np.maximum(x, 1e-300)); gt = np.log(np.maximum(tau, 1e-300))
    else:
        g = lambda x: np.where(x > 0, np.maximum(x, 1e-300) ** rho / rho, -np.inf if rho < 0 else 0.0); gt = tau ** rho / rho
    target = m * gt
    p = 1.0 / (1.0 - rho)
    def xof(lam):                                  # (T,) multiplier -> (T,m)
        with np.errstate(divide='ignore', invalid='ignore'):
            x = (lam[:, None] / W) ** p
        return np.clip(x, lo, hi)
    F = lambda x: g(x).sum(1) - target
    already = F(lo) >= 0
    feas = F(hi) >= -1e-12
    llo = np.full(T, -60.0); lhi = np.full(T, 60.0)   # log-lambda bracket (scores are O(1..100), W moderate): widen by data
    # data-driven bracket
    with np.errstate(divide='ignore', invalid='ignore'):
        hb = np.log(np.nanmax(np.where(hi > 0, W * np.maximum(hi, 1e-300) ** (1 - rho), 0), 1) + 1e-300) + 1
        lb = np.log(np.nanmin(np.where(lo > 0, W * np.maximum(lo, 1e-300) ** (1 - rho), np.inf), 1)) - 1
    lhi = np.where(np.isfinite(hb), hb, 60.0); llo = np.where(np.isfinite(lb), lb, -60.0) - 40.0
    for _ in range(iters):
        mid = 0.5 * (llo + lhi)
        ok = F(xof(np.exp(mid))) >= 0
        lhi = np.where(ok, mid, lhi); llo = np.where(ok, llo, mid)
    x = xof(np.exp(lhi)); d = x - s0
    cost = (W * d).sum(1)
    cost = np.where(already, 0.0, np.where(feas, cost, INF))
    d = np.where(already[:, None], 0.0, d); d[~feas] = np.nan
    return cost, d

def solve_min(s0, tau, W, cap):
    d = np.maximum(tau[:, None] - s0, 0.0)
    feas = (d <= cap + 1e-12).all(1)
    cost = np.where(feas, (W * d).sum(1), INF)
    d[~feas] = np.nan
    return cost, d

# ---------------------------------------------------------------- order statistics
def solve_median_odd(s0, tau, W, cap):
    """m odd: median >= tau iff >= (m+1)/2 tasks have x >= tau; choose cheapest."""
    T, m = s0.shape; q = (m + 1) // 2
    need = np.maximum(tau[:, None] - s0, 0.0)
    c = np.where(need <= cap + 1e-12, W * need, INF)
    o = np.argsort(c, 1, kind='stable')[:, :q]
    cc = np.take_along_axis(c, o, 1)
    cost = cc.sum(1)
    d = np.zeros((T, m)); np.put_along_axis(d, o, np.take_along_axis(need, o, 1), 1)
    d[~np.isfinite(cost)] = np.nan
    return cost, d

def solve_trimmed_milp(s0, tau, k, W, cap, time_limit=20, log=None):
    """Exact trimmed mean (drop k lowest & k highest), j=m-2k kept, via MILP per target (see docs): returns cost, delta."""
    T, m = s0.shape; j = m - 2 * k
    cost = np.full(T, INF); D = np.full((T, m), np.nan)
    for i in range(T):
        s = s0[i]; w = W[i]; cp = cap[i]
        if trimmed_mean(s[None], k)[0] >= tau[i] - 1e-12:
            cost[i] = 0; D[i] = 0; continue
        # vars: d(m), z(m), theta, u(m)
        nv = 3 * m + 1; c = np.concatenate([w, np.zeros(2 * m + 1)])
        A = []; lb = []; ub = []
        # sum(s+d) - sum z s - k theta - sum u >= j tau
        r = np.zeros(nv); r[:m] = 1; r[m:2 * m] = -s; r[2 * m] = -k; r[2 * m + 1:] = -1
        A.append(r); lb.append(j * tau[i] - s.sum()); ub.append(np.inf)
        for t in range(m):  # u_t >= s_t + d_t - theta
            r = np.zeros(nv); r[2 * m + 1 + t] = 1; r[t] = -1; r[2 * m] = 1
            A.append(r); lb.append(s[t]); ub.append(np.inf)
            r = np.zeros(nv); r[t] = 1; r[m + t] = cp[t]            # d_t + cap_t z_t <= cap_t
            A.append(r); lb.append(-np.inf); ub.append(cp[t])
        r = np.zeros(nv); r[m:2 * m] = 1; A.append(r); lb.append(k); ub.append(k)
        integrality = np.concatenate([np.zeros(m), np.ones(m), np.zeros(m + 1)])
        bl = np.concatenate([np.zeros(m), np.zeros(m), [-np.inf], np.zeros(m)])
        bu = np.concatenate([cp, np.ones(m), [np.inf], np.full(m, np.inf)])
        res = milp(c, constraints=LinearConstraint(np.array(A), lb, ub), integrality=integrality, bounds=Bounds(bl, bu),
                   options=dict(time_limit=time_limit, mip_rel_gap=1e-9))
        if log is not None: log.append((i, int(res.status), getattr(res, 'mip_gap', None), getattr(res, 'mip_dual_bound', None), res.fun if res.x is not None else None))
        if res.status == 0 or (res.x is not None and res.status == 1):
            cost[i] = res.fun; D[i] = res.x[:m]
    return cost, D


def solve_convex_pm(s0, tau, rho, W, cap):
    """Power mean with rho > 1 (feasible set = complement of a convex set): an optimum has at most one task strictly inside (0, cap);
    enumerate which tasks are pushed to their cap (2^m subsets) and which single task is partial.  Intended for m <= 12."""
    T, m = s0.shape; assert rho > 1 and m <= 12
    P0 = s0 ** rho; P1 = (s0 + cap) ** rho; need_tot = m * tau ** rho
    best = np.full(T, INF); bd = np.full((T, m), np.nan)
    for mask in range(2 ** m):
        F = np.array([(mask >> t) & 1 for t in range(m)], bool)
        base = np.where(F[None, :], P1, P0).sum(1)                       # all tasks at floor or cap
        cf = (W * cap)[:, F].sum(1)
        for j in [-1] + [t for t in range(m) if not F[t]]:
            if j < 0:
                ok = base >= need_tot - 1e-12; cost = cf; d = np.where(F[None, :], cap, 0.0)
            else:
                need = need_tot - (base - P0[:, j])                       # required x_j^rho
                xj = np.maximum(need, 0.0) ** (1.0 / rho)
                dj = np.maximum(xj - s0[:, j], 0.0)
                ok = (dj <= cap[:, j] + 1e-12) & (dj > 0); cost = cf + W[:, j] * dj
                d = np.where(F[None, :], cap, 0.0); d[:, j] = dj
            upd = ok & (cost < best - 1e-15)
            best = np.where(upd, cost, best); bd[upd] = d[upd]
    return best, bd
