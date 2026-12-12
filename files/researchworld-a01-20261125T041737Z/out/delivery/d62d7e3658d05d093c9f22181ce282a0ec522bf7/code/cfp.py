"""Exact solvers for the cost of first place (CFP) under static competitors.

Conventions (see design.md): S is M x n (higher better), t the target row, rivals fixed.
Plan = delta in [0, h] added to row t. Cost c(delta) = sum_j c_j delta_j (c_j = 1: points; c_j = 1/sigma_j: z-units).
'First' = weakly first (t >= every rival on the aggregate; infimum of strict first on continuous uplift).
Every solver returns (cost, delta) with cost = inf, delta = None when infeasible under the caps h.
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix, csr_matrix

INF = float("inf")


# ---------- linear (weighted-mean) rules ----------
def linear_cfp(S, t, w, c, h, K=None):
    """min sum c_j d_j s.t. sum w_j (S_tj+d_j) >= max_r sum w_j S_rj, 0<=d<=h, at most K tasks touched (K=None: free).
    Fractional knapsack when K is None (exact); MILP otherwise."""
    M, n = S.shape
    sc = S @ w
    rv = np.delete(np.arange(M), t)
    G = max(0.0, sc[rv].max() - sc[t])
    if G <= 1e-15:
        return 0.0, np.zeros(n)
    if K is None:
        order = np.argsort(c / w)  # cheapest cost per unit of aggregate gain first
        d = np.zeros(n); need = G
        for j in order:
            cap = w[j] * h[j]
            take = min(need, cap)
            d[j] = take / w[j]; need -= take
            if need <= 1e-15: break
        if need > 1e-9: return INF, None
        return float(c @ d), d
    # MILP: vars d (n), u (n binary)
    cobj = np.concatenate([c, np.zeros(n)])
    A = lil_matrix((n + 2, 2 * n))
    lo = np.zeros(n + 2); hi = np.zeros(n + 2)
    for j in range(n):
        A[j, j] = 1; A[j, n + j] = -h[j]; lo[j] = -np.inf; hi[j] = 0  # d_j <= h_j u_j
    A[n, :n] = w; lo[n] = G; hi[n] = np.inf
    A[n + 1, n:] = 1; lo[n + 1] = 0; hi[n + 1] = K
    res = milp(cobj, constraints=LinearConstraint(csr_matrix(A), lo, hi),
               integrality=np.concatenate([np.zeros(n), np.ones(n)]),
               bounds=Bounds(np.zeros(2 * n), np.concatenate([h, np.ones(n)])))
    if res.status != 0: return INF, None
    d = res.x[:n]; d[d < 1e-12] = 0
    return float(c @ d), d


# ---------- k-th largest rules ----------
def kth_largest(S, k):
    return -np.sort(-S, axis=1)[:, k - 1]


def lk_cfp(S, t, k, c, h, K=None):
    """Rule L_k(x) = k-th largest score of x. theta = best rival's L_k. t needs >= k tasks with score >= theta.
    Cost = sum of the (k - m0) cheapest c_j (theta - S_tj) among tasks below theta (feasible if gap <= h_j).
    Breadth is forced: exactly k - m0 tasks; K < k - m0 is infeasible."""
    M, n = S.shape
    rv = np.delete(np.arange(M), t)
    theta = kth_largest(S[rv], k).max()
    gap = np.maximum(theta - S[t], 0.0)
    m0 = int((gap == 0).sum())
    need = max(0, k - m0)
    if need == 0: return 0.0, np.zeros(n)
    if K is not None and need > K: return INF, None
    cand = np.where((gap > 0) & (gap <= h + 1e-12))[0]
    if len(cand) < need: return INF, None
    cj = c[cand] * gap[cand]
    pick = cand[np.argsort(cj)[:need]]
    d = np.zeros(n); d[pick] = gap[pick]
    return float(c @ d), d


# ---------- power means (p > 1: vertex DP; p < 1: convex; p = 1 -> linear_cfp) ----------
def power_mean(X, p):
    X = np.asarray(X, float)
    if p == 0: return np.exp(np.log(np.maximum(X, 1e-300)).mean(-1))
    return np.mean(X ** p, axis=-1) ** (1.0 / p)


def power_low_cfp(S, t, p, h):
    """0 < p < 1: M_p is concave, so with L1 cost the minimum is a water-filling: touched tasks are raised to a common
    level lam, d_j = clip(lam - S_tj, 0, h_j) (equal marginal gain). Bisection on lam. Weakest tasks are touched first."""
    M, n = S.shape
    rv = np.delete(np.arange(M), t)
    theta = power_mean(S[rv], p).max()
    if power_mean(S[t], p) >= theta - 1e-15: return 0.0, np.zeros(n)
    if power_mean(S[t] + h, p) < theta - 1e-12: return INF, None
    lo, hi = S[t].min(), (S[t] + h).max()
    for _ in range(100):
        mid = (lo + hi) / 2
        if power_mean(S[t] + np.clip(mid - S[t], 0, h), p) >= theta: hi = mid
        else: lo = mid
    d = np.clip(hi - S[t], 0, h)
    return float(d.sum()), d


def power_cfp(S, t, p, h, c=None, grid=0.01, K=None):
    """Power-mean rule M_p, L1 cost in the units of S (c is all ones; z-unit cost for power means is not implemented).
    p > 1: a minimal-cost plan is a vertex of {d>=0, sum d = B, d<=h} (maximising a convex function): a set F of tasks
    filled to their caps plus one task partly filled. Exact search: knapsack DP over the budget on a `grid` over the
    full set, partial task by root finding. Returns the cost to within `grid`.
    0 < p < 1 and p < 0: SLSQP-free exact water-filling is not needed on the data (not used in results; see design.md).
    """
    M, n = S.shape
    rv = np.delete(np.arange(M), t)
    theta = power_mean(S[rv], p).max()
    if power_mean(S[t], p) >= theta - 1e-15: return 0.0, np.zeros(n)
    if power_mean(S[t] + h, p) < theta - 1e-12: return INF, None
    assert p > 1
    target = n * theta ** p  # need sum (S_tj+d_j)^p >= target
    base = (S[t] ** p).sum()
    need = target - base
    phi = lambda j, r: (S[t, j] + r) ** p - S[t, j] ** p
    hg = np.floor(h / grid + 1e-9).astype(int)  # caps on the grid (rounded down; remainder handled by the partial task)
    # upper bound on the optimal cost: fill tasks strongest-first to their caps (feasible plan), then cut the DP there
    ub = 0.0; cur = S[t].copy()
    for j in np.argsort(-S[t]):
        cur[j] += h[j]; ub += h[j]
        if (cur ** p).mean() >= theta ** p: break
    Bmax = int(np.ceil(min(ub, h.sum()) / grid)) + 1
    best = (INF, None)
    NEG = -1e300
    # V[b] = best value of filling a subset of tasks (excluding the partial one) to exact total b grid units
    # prefix/suffix DP so that each excluded task costs O(Bmax) not a rerun
    def add(V, j):
        W = V.copy(); g = hg[j]
        if g == 0 or g > Bmax: return W
        W[g:] = np.maximum(W[g:], V[:-g] + phi(j, g * grid)) if g > 0 else W[g:]
        return W
    V0 = np.full(Bmax + 1, NEG); V0[0] = 0
    pre = [V0]
    for j in range(n): pre.append(add(pre[-1], j))
    suf = [None] * (n + 1); suf[n] = V0
    for j in range(n - 1, -1, -1): suf[j] = add(suf[j + 1], j)
    for jp in range(n):
        # combine prefix and suffix: best value with subsets of tasks != jp at exact budget b
        a, b_ = pre[jp], suf[jp + 1]
        # (max,+) convolution of two arrays: O(Bmax^2) too slow; instead run DP forward from pre[jp] over tasks > jp
        V = pre[jp]
        for j in range(jp + 1, n): V = add(V, j)
        # partial task jp gets remainder r in [0, h_jp]; total cost = b + r; need V[b] + phi(jp, r) >= need
        bs = np.where(V > NEG / 2)[0]
        for b in bs:
            if V[b] + phi(jp, h[jp]) < need - 1e-12:
                continue
            # smallest r in [0,h_jp] with V[b]+phi(jp,r)>=need
            if V[b] >= need: r = 0.0
            else:
                lo, hi = 0.0, h[jp]
                for _ in range(60):
                    mid = (lo + hi) / 2
                    if V[b] + phi(jp, mid) >= need: hi = mid
                    else: lo = mid
                r = hi
            cost = b * grid + r
            if cost < best[0] - 1e-12: best = (cost, (jp, b, r))
    if best[1] is None: return INF, None
    jp, b, r = best[1]
    # reconstruct F by backward search over tasks (re-run DP storing choices)
    d = np.zeros(n)
    # recompute V with jp excluded, storing layers
    layers = [V0]
    order = [j for j in range(n) if j != jp]
    for j in order: layers.append(add(layers[-1], j))
    bb = b
    for idx in range(len(order) - 1, -1, -1):
        j = order[idx]; g = hg[j]
        if abs(layers[idx + 1][bb] - layers[idx][bb]) < 1e-12 and layers[idx][bb] > NEG / 2:
            continue
        d[j] = g * grid; bb -= g
    d[jp] = r
    return float(d.sum()), d


# ---------- Borda (= mean rank = HELM-style mean win rate), exact ILP with endogenous rivals ----------
def borda_scores(S):
    """B_x = sum_j #{y != x : S_xj > S_yj} + 0.5 * #{y != x : S_xj == S_yj}."""
    M, n = S.shape
    B = np.zeros(M)
    for j in range(n):
        s = S[:, j]
        srt = np.sort(s)
        lt = np.searchsorted(srt, s, "left"); le = np.searchsorted(srt, s, "right")
        B += lt + 0.5 * (le - lt - 1)
    return B


def borda_cfp(S, t, c, h, K=None, time_limit=120, return_plan=True, verbose=False):
    """Min sum c_j d_j such that after the uplift t's Borda score >= every rival's (weak first).
    Per task j, t passes l_j rivals (the l_j nearest at or above it). Pass of a tied rival is worth 0.5 to t and costs
    that rival 0.5 and has zero cost; a pass of a strictly higher rival is worth 1 / costs it 1.
    y[j,l] = 1 iff l_j >= l (nested). Rival r binds: B_r - sum_j loss_rj y[j,pos_j(r)] <= B_t + sum_jl gain_jl y[j,l].
    Returns (cost, delta, info)."""
    M, n = S.shape
    B = borda_scores(S)
    rv = np.array([r for r in range(M) if r != t])
    bind = rv[B[rv] > B[t] + 1e-12]
    if len(bind) == 0: return 0.0, np.zeros(n), dict(L=0, nvars=0)
    # per-task above lists (ties and above), sorted ascending by score, within cap
    idx_of = {}  # (j,l) -> var index
    cols = []  # (j, l, rival, incr, gain)
    for j in range(n):
        above = np.where((S[:, j] >= S[t, j]) & (np.arange(M) != t) & (S[:, j] - S[t, j] <= h[j] + 1e-12))[0]
        above = above[np.argsort(S[above, j], kind="stable")]
        prev = S[t, j]
        for l, r in enumerate(above, 1):
            tie = S[r, j] == S[t, j]
            cols.append((j, l, r, c[j] * (S[r, j] - prev), 0.5 if tie else 1.0))
            prev = S[r, j]
    nv = len(cols)
    if nv == 0: return INF, None, dict(L=0, nvars=0)
    ob = np.array([x[3] for x in cols])
    j_arr = np.array([x[0] for x in cols]); r_arr = np.array([x[2] for x in cols]); g_arr = np.array([x[4] for x in cols])
    for v, x in enumerate(cols): idx_of[(x[0], x[1])] = v
    rows = []; lo = []; hi = []
    from collections import defaultdict
    # nesting y[j,l] <= y[j,l-1]
    A = lil_matrix((0, 0))
    entries = []  # (row, col, val)
    nr = 0
    for (j, l), v in idx_of.items():
        if l > 1:
            entries += [(nr, v, 1.0), (nr, idx_of[(j, l - 1)], -1.0)]; lo.append(-np.inf); hi.append(0.0); nr += 1
    # rival constraints: sum_v (gain_v + loss_v[r]) y_v >= B_r - B_t
    Rc = g_arr[None, :] * (1.0 + (r_arr[None, :] == bind[:, None]))  # gain plus the rival's own loss when it is the one passed
    Rm = csr_matrix(Rc)
    lo += list(B[bind] - B[t]); hi += [np.inf] * len(bind)
    rival_row0 = nr; nr += len(bind)
    ncol = nv
    integrality = np.ones(nv)
    cobj = ob.copy()
    if K is not None:
        # u_j >= y[j,first positive-cost pass]; tied (zero-cost) passes are epsilon moves and not counted
        us = {}
        for j in range(n):
            vs = [v for v in range(nv) if j_arr[v] == j and ob[v] > 0]
            if vs: us[j] = vs
        ncol = nv + len(us)
        for q, (j, vs) in enumerate(us.items()):
            first = min(vs, key=lambda v: cols[v][1])
            entries += [(nr, first, 1.0), (nr, nv + q, -1.0)]; lo.append(-np.inf); hi.append(0.0); nr += 1
        for q in range(len(us)): entries.append((nr, nv + q, 1.0))
        lo.append(-np.inf); hi.append(K); nr += 1
        cobj = np.concatenate([ob, np.zeros(len(us))]); integrality = np.ones(ncol)
    from scipy.sparse import coo_matrix, vstack
    ea = np.array([e[0] for e in entries], int); eb = np.array([e[1] for e in entries], int); ev = np.array([e[2] for e in entries])
    Am = coo_matrix((ev, (ea, eb)), shape=(nr, ncol)).tocsr()
    Rpad = coo_matrix((Rm.data, (Rm.nonzero()[0] + rival_row0, Rm.nonzero()[1])), shape=(nr, ncol)).tocsr()
    Am = Am + Rpad
    res = milp(cobj, constraints=LinearConstraint(Am, np.array(lo), np.array(hi)),
               integrality=integrality, bounds=Bounds(np.zeros(ncol), np.ones(ncol)),
               options=dict(time_limit=time_limit, disp=verbose))
    if res.x is None:
        return INF, None, dict(status=res.status, nvars=nv, optimal=(res.status == 2))  # status 2: proven infeasible
    optimal = res.status == 0
    y = np.round(res.x[:nv])
    d = np.zeros(n); Lp = np.zeros(n)
    for v in range(nv):
        if y[v] > 0.5:
            j = j_arr[v]; l = cols[v][1]
            d[j] = max(d[j], S[cols[v][2], j] - S[t, j]); Lp[j] = max(Lp[j], l)
    return float(c @ d), d, dict(L=float(sum(g_arr[v] for v in range(nv) if y[v] > 0.5)), passes=Lp, nvars=nv, optimal=optimal, status=res.status,
                                  gap=float(res.mip_gap) if hasattr(res, "mip_gap") and res.mip_gap is not None else 0.0)


def rank_of(agg, t):
    """1 + number of rows strictly above t; and whether t is weakly first."""
    return 1 + int((np.delete(agg, t) > agg[t] + 1e-12).sum())
