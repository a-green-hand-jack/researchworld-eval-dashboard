"""Targeted-investment game on a multi-task leaderboard.

Setting.  Board: score matrix S (n models x m tasks, higher is better, scale 0..cap).
A developer owns target model t and may raise t's score on tasks of its choice (all other
models are fixed).  The target "wins" if it is *strictly* first under aggregation rule A.

Two investment measures are solved for every rule:
  * 'cost'  : minimum total score gain  sum_j delta_j  (free allocation, delta_j <= cap_j - S_tj)
  * 'count' : minimum number of targeted tasks k when every targeted task can be raised by
              at most g points (g=None: up to the cap).  Raising a targeted task by the full
              allowance is without loss of generality because every rule is monotone in t's scores
              (see paper, Prop. 1).

Cardinal rules (mean, zmean, order statistics incl. median/min/max) are solved in closed form,
ordinal rules (borda, plurality, copeland) by MILP (scipy/HiGHS) with lazy rival constraints.
All solutions are re-checked by direct simulation (`first_strict`).
"""
import itertools
import math
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix

EPS = 1e-6          # score points: margin needed to pass a model / to beat a rival aggregate
INF = float("inf")

CARDINAL = ["mean", "zmean", "median", "min", "q25", "q75", "max"]
ORDINAL = ["borda", "plurality", "copeland"]
ALL_RULES = CARDINAL + ORDINAL


def sc(a, b):
    """score of a against b: 1 win, .5 tie, 0 loss (elementwise, broadcasting)."""
    return (a > b).astype(float) + 0.5 * (a == b)


def os_index(rule, m):
    """1-based order-statistic index p for a rule (p-th smallest value), or None."""
    if rule == "min":
        return 1
    if rule == "max":
        return m
    if rule == "q25":
        return max(1, math.ceil(0.25 * m))
    if rule == "q75":
        return max(1, math.ceil(0.75 * m))
    return None


class Board:
    def __init__(self, S, names=None):
        self.S = np.asarray(S, dtype=float)
        self.n, self.m = self.S.shape
        self.names = list(names) if names is not None else [str(i) for i in range(self.n)]
        sd = self.S.std(0)
        self.zw = 1.0 / np.where(sd > 0, sd, 1.0)   # z-score weights, frozen at the original board
        self._cnt = None
        self.cop_base = None

    # ---- pairwise counts -------------------------------------------------
    @property
    def cnt(self):
        """cnt[i,k] = number of tasks on which i beats k (ties 1/2); diagonal = m/2 (unused)."""
        if self._cnt is None:
            n, m = self.n, self.m
            c = np.zeros((n, n), dtype=np.float32)
            for j in range(m):
                col = self.S[:, j]
                c += (col[:, None] > col[None, :]).astype(np.float32)
                c += 0.5 * (col[:, None] == col[None, :]).astype(np.float32)
            np.fill_diagonal(c, m / 2.0)
            self._cnt = c
            self.cop_base = copeland_from_cnt(c, m)
        return self._cnt


def borda_points(S):
    """(n x m) points of each model on each task: #beaten + 0.5 #tied (others)."""
    n, m = S.shape
    out = np.zeros_like(S)
    for j in range(m):
        s = np.sort(S[:, j])
        lo = np.searchsorted(s, S[:, j], "left")
        hi = np.searchsorted(s, S[:, j], "right")
        out[:, j] = lo + 0.5 * (hi - lo - 1)
    return out


def copeland_from_cnt(cnt, m):
    n = cnt.shape[0]
    sig = np.where(cnt > m / 2.0, 1.0, np.where(cnt == m / 2.0, 0.5, 0.0))
    np.fill_diagonal(sig, 0.0)
    return sig.sum(1)


def agg_scores(S, rule, zw=None):
    """Aggregate score per model (higher = better)."""
    S = np.asarray(S, float)
    n, m = S.shape
    if rule == "mean":
        return S.mean(1)
    if rule == "zmean":
        return (S * zw).sum(1) / zw.sum()
    if rule == "median":
        return np.median(S, 1)
    p = os_index(rule, m)
    if p is not None:
        return np.sort(S, 1)[:, p - 1]
    if rule == "borda":
        return borda_points(S).sum(1)
    if rule == "plurality":
        return (S == S.max(0, keepdims=True)).sum(1).astype(float)
    if rule == "copeland":
        return copeland_from_cnt(Board(S).cnt, m)
    raise ValueError(rule)


def agg_with_row(board, t, row, rule):
    """Aggregate scores after replacing t's row (fast path for copeland: only row/column t change)."""
    if rule == "copeland":
        n, m = board.n, board.m
        cnt = board.cnt   # also fills board.cop_base
        new = np.zeros(n)
        for j in range(m):
            new += sc(row[j], board.S[:, j])
        new[t] = m / 2.0
        sig_old = np.where(cnt[:, t] > m / 2, 1.0, np.where(cnt[:, t] == m / 2, 0.5, 0.0))   # i vs t before
        cnt_it_new = m - new
        sig_new = np.where(cnt_it_new > m / 2, 1.0, np.where(cnt_it_new == m / 2, 0.5, 0.0))
        base = board.cop_base
        a = base - sig_old + sig_new
        sig_t = np.where(new > m / 2, 1.0, np.where(new == m / 2, 0.5, 0.0))
        sig_t[t] = 0.0
        a[t] = sig_t.sum()
        return a
    S = board.S.copy()
    S[t] = row
    return agg_scores(S, rule, board.zw)


def first_strict(board, t, row, rule):
    """Is t strictly first when its row is replaced by `row`?"""
    a = agg_with_row(board, t, row, rule)
    return bool(a[t] > np.max(np.delete(a, t)))


def rank_of(board, t, rule):
    a = agg_scores(board.S, rule, board.zw)
    return int(1 + np.sum(a > a[t]))


# =========================================================================
# cardinal rules: closed forms
# =========================================================================
def _weights(board, rule):
    return board.zw / board.zw.sum() if rule == "zmean" else np.full(board.m, 1.0 / board.m)


def solve_cardinal(board, t, rule, cap, mode, g=None):
    """Returns dict(first0, value, plan) ; value = cost (mode 'cost') or k (mode 'count').
    plan: {task: new_score}.  value=inf if infeasible."""
    S, m = board.S, board.m
    s = S[t]
    cap = np.broadcast_to(np.asarray(cap, float), (m,)).copy()
    h = np.maximum(cap - s, 0.0)
    a = agg_scores(S, rule, board.zw)
    others = np.delete(a, t)
    L = others.max()
    if a[t] > L:
        return dict(first0=True, value=0.0, plan={})
    allow = h if g is None else np.minimum(h, g)

    # ---------- weighted means --------------------------------------------
    if rule in ("mean", "zmean"):
        w = _weights(board, rule)
        D = L + EPS - float(w @ s)
        if mode == "cost2":                     # min sum delta^2  s.t. w.delta >= D, 0<=delta<=h  (KKT: delta=min(h, lam*w))
            if float(w @ h) < D - 1e-12:
                return dict(first0=False, value=INF, plan={})
            lo, hi = 0.0, D / float(np.sum(w * w)) * 1.0
            hi = max(hi, 1.0)
            while float(w @ np.minimum(h, hi * w)) < D:
                hi *= 2
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if float(w @ np.minimum(h, mid * w)) >= D:
                    hi = mid
                else:
                    lo = mid
            d = np.minimum(h, hi * w)
            plan = {int(j): float(s[j] + d[j]) for j in np.where(d > 0)[0]}
            return dict(first0=False, value=float(np.sum(d ** 2)), plan=plan)
        if mode == "cost":
            order = np.argsort(-w, kind="stable")
            rem, cost, plan = D, 0.0, {}
            for j in order:
                if rem <= 1e-15:
                    break
                if h[j] <= 0:
                    continue
                d = min(h[j], rem / w[j])
                plan[int(j)] = s[j] + d
                cost += d
                rem -= w[j] * d
            if rem > 1e-9:
                return dict(first0=False, value=INF, plan={})
            return dict(first0=False, value=cost, plan=plan)
        vals = w * allow
        order = np.argsort(-vals, kind="stable")
        cum, k, plan = 0.0, 0, {}
        for j in order:
            if vals[j] <= 0:
                break
            cum += vals[j]
            k += 1
            plan[int(j)] = s[j] + allow[j]
            if cum >= D - 1e-12:
                return dict(first0=False, value=float(k), plan=plan)
        return dict(first0=False, value=INF, plan={})

    # ---------- order statistics (min, quantiles, odd median) ---------------
    p = os_index(rule, m)
    if rule == "median" and m % 2 == 1:
        p = (m + 1) // 2
    if p is not None:
        Lp = L + EPS
        need = (m - p + 1) - int(np.sum(s >= Lp))
        short = Lp - s
        elig = (short > 0) & (short <= allow + 1e-12) & (cap >= Lp)
        idx = np.where(elig)[0]
        if len(idx) < need:
            return dict(first0=False, value=INF, plan={})
        idx = idx[np.argsort(short[idx], kind="stable")][:need]
        plan = {int(j): Lp for j in idx}
        val = float(short[idx].sum()) if mode == "cost" else (float((short[idx] ** 2).sum()) if mode == "cost2" else float(need))
        return dict(first0=False, value=val, plan=plan)

    # ---------- even-m median: mean of the two middle values --------------------
    assert rule == "median" and m % 2 == 0
    return _median_even(board, t, s, cap, h, allow, L, mode)


def _median_even(board, t, s, cap, h, allow, L, mode):
    m = board.m
    a_ = m // 2
    T = 2 * (L + EPS)  # need y_[a] + y_[a+1] >= T  (i-th largest values)
    if mode == "count":
        assert m <= 14, "even-m median breadth uses subset enumeration"
        for k in range(1, m + 1):
            for sub in itertools.combinations(range(m), k):
                y = s.copy()
                sub = list(sub)
                y[sub] = s[sub] + allow[sub]
                ys = np.sort(y)[::-1]
                if ys[a_ - 1] + ys[a_] >= T - 1e-12:
                    return dict(first0=False, value=float(k), plan={int(j): float(y[j]) for j in sub})
        return dict(first0=False, value=INF, plan={})
    # cost / cost2: uniform cap required (convex in the split point x)
    assert np.allclose(cap, cap[0]), "even-m median cost needs a uniform cap"
    C = cap[0]
    Lp = T / 2
    if Lp > C:
        return dict(first0=False, value=INF, plan={})
    order = np.argsort(-s, kind="stable")
    sd = s[order]  # descending

    pw = 2 if mode == "cost2" else 1

    def f(x):
        z = T - x
        return float(np.sum(np.maximum(x - sd[:a_], 0.0) ** pw) + max(z - sd[a_], 0.0) ** pw)

    lo, hi = Lp, min(C, T)
    cand = {lo, hi, T - sd[a_]}
    cand.update(float(v) for v in sd[:a_])
    xs = [min(max(x, lo), hi) for x in cand]
    if pw == 2:          # convex piecewise quadratic: refine inside every interval between breakpoints
        from scipy.optimize import minimize_scalar
        bp = sorted(set(xs))
        for u, v_ in zip(bp[:-1], bp[1:]):
            r_ = minimize_scalar(f, bounds=(u, v_), method="bounded", options=dict(xatol=1e-11))
            xs.append(float(r_.x))
    x = min(xs, key=f)
    z = T - x
    plan = {}
    for rank_i, j in enumerate(order[: a_ + 1]):
        lvl = x if rank_i < a_ else z
        if lvl > s[j]:
            plan[int(j)] = float(lvl)
    return dict(first0=False, value=f(x), plan=plan)


# =========================================================================
# ordinal rules: MILP
# =========================================================================
def _levels_cost(board, t, cap, max_levels=None):
    """per-task candidate levels for cost minimisation: just above each model that is >= s_t.
    max_levels: keep an evenly (rank-)spaced subset incl. the highest level -> result is only an upper bound."""
    S, m = board.S, board.m
    lv = []
    for j in range(m):
        v = S[:, j]
        v = np.delete(v, t)
        v = v[v >= S[t, j]]
        v = np.minimum(v + EPS, cap[j])
        v = np.unique(v[v > S[t, j]])
        if max_levels is not None and len(v) > max_levels:
            v = v[np.unique(np.round(np.linspace(0, len(v) - 1, max_levels)).astype(int))]
        lv.append(v)
    return lv


def _task_tables(board, t, rule, j, vals, riv):
    """For task j and candidate levels vals (K,), return
    margin contributions marg[K+1, R] (row 0 = baseline) for additive rules,
    plus P for copeland (K+1, n)."""
    S = board.S
    col = S[:, j]
    levels = np.concatenate([[col[t]], vals])           # level 0 = no raise
    others = np.delete(np.arange(board.n), t)
    if rule == "borda":
        pts = board.pts_cache[:, j]
        P = sc(levels[:, None], col[None, :])            # (K+1, n): t's score vs i
        tcon = P[:, others].sum(1)
        bex = pts[riv] - sc(col[riv], col[t])
        rcon = bex[None, :] + sc(col[riv][None, :], levels[:, None])
        return tcon[:, None] - rcon
    if rule == "plurality":
        mx_oth = col[others].max()
        tcon = (levels >= mx_oth).astype(float)
        wex = (col[riv] == mx_oth).astype(float)
        rcon = wex[None, :] * (col[riv][None, :] >= levels[:, None])
        return tcon[:, None] - rcon
    raise ValueError(rule)


def _cop_P(board, t, j, levels):
    col = board.S[:, j]
    return sc(levels[:, None], col[None, :])             # (K+1, n)


def solve_ordinal(board, t, rule, cap, mode, g=None, time_limit=120.0, max_rounds=60,
                  init_rivals=25, max_levels=None):
    """MILP for borda / plurality / copeland.  Returns dict(first0, value, plan, status, gap)."""
    S, n, m = board.S, board.n, board.m
    cap = np.broadcast_to(np.asarray(cap, float), (m,)).copy()
    if rule == "borda" and not hasattr(board, "pts_cache"):
        board.pts_cache = borda_points(S)
    a0 = agg_scores(S, rule, board.zw)
    if a0[t] > np.max(np.delete(a0, t)):
        return dict(first0=True, value=0.0, plan={}, status="optimal", gap=0.0)

    # ---- candidate levels per task
    if mode in ("cost", "cost2"):
        lv = _levels_cost(board, t, cap, max_levels)
    else:
        lv = []
        gv = None if g is None else np.broadcast_to(np.asarray(g, float), (m,))
        for j in range(m):
            top = cap[j] if gv is None else min(S[t, j] + gv[j], cap[j])
            lv.append(np.array([top]) if top > S[t, j] else np.array([]))
    K = [len(v) for v in lv]
    off = np.concatenate([[0], np.cumsum(K)])
    V = int(off[-1])
    if V == 0:
        return dict(first0=False, value=INF, plan={}, status="infeasible", gap=0.0)
    gain = np.concatenate([lv[j] - S[t, j] for j in range(m)]) if V else np.zeros(0)
    obj_x = gain if mode == "cost" else (gain ** 2 if mode == "cost2" else np.ones(V))
    others = np.delete(np.arange(n), t)

    # -------- Copeland-specific precomputation
    if rule == "copeland":
        cnt = board.cnt.astype(float)
        cop0 = copeland_from_cnt(cnt.astype(np.float32), m)
        cnt_t0 = cnt[t].copy()
        Pj = [_cop_P(board, t, j, np.concatenate([[S[t, j]], lv[j]])) for j in range(m)]
        base_col = [Pj[j][0] for j in range(m)]
        var = np.array([i for i in others if cnt_t0[i] <= m / 2.0])   # opponents t may still gain on
        nv = len(var)
        # delta count per level for variable opponents:  (V, nv)
        dcnt = np.zeros((V, nv))
        for j in range(m):
            if K[j]:
                dcnt[off[j]:off[j + 1]] = Pj[j][1:][:, var] - base_col[j][var][None, :]
        # c0_r: copeland of r excluding t  (sum over i != t,r of sigma)
        sig_rt = np.where(cnt[:, t] > m / 2, 1.0, np.where(cnt[:, t] == m / 2, 0.5, 0.0))
        c0 = cop0 - sig_rt
        pos_in_var = {int(i): q for q, i in enumerate(var)}

    # -------- additive rules: margin matrix for rival subset
    def margin_rows(riv):
        R = len(riv)
        A = np.zeros((R, V))
        b = np.zeros(R)
        for j in range(m):
            tab = _task_tables(board, t, rule, j, lv[j], riv)    # (K+1, R)
            b += tab[0]
            if K[j]:
                A[:, off[j]:off[j + 1]] = (tab[1:] - tab[0][None, :]).T
        return A, b

    tau = 0.5 if rule == "borda" else 1.0
    active = []

    def current_values():
        return agg_scores(S, rule, board.zw)

    if rule == "copeland":
        order_all = others[np.argsort(-cop0[others])]
    elif rule == "borda":
        order_all = others[np.argsort(-board.pts_cache.sum(1)[others])]
    else:
        order_all = others[np.argsort(-a0[others])]
    active = [int(i) for i in order_all[:init_rivals]]

    t_start_limit = time_limit
    import time
    t0 = time.time()
    best = None
    for rnd in range(max_rounds):
        riv = np.array(active)
        R = len(riv)
        rows, lo = [], []
        # one level per task
        Aone = np.zeros((m, V + (2 * nv if rule == "copeland" else 0)))
        for j in range(m):
            Aone[j, off[j]:off[j + 1]] = 1
        nvar = V + (2 * nv if rule == "copeland" else 0)
        cons = [LinearConstraint(csr_matrix(Aone), -np.inf, 1.0)]
        if rule != "copeland":
            A, b = margin_rows(riv)
            Afull = csr_matrix(A)
            cons.append(LinearConstraint(Afull, tau - b, np.inf))
        else:
            # variables: x (V), A_i (nv), B_i (nv)
            # u_i = cnt0_i - m/2 + dcnt_i . x
            u0 = cnt_t0[var] - m / 2.0
            Mbig = m / 2.0 + 1.0
            Ai = np.zeros((nv, nvar)); Bi = np.zeros((nv, nvar))
            Ai[:, :V] = dcnt.T
            Bi[:, :V] = dcnt.T
            idxA = V + np.arange(nv); idxB = V + nv + np.arange(nv)
            # A_i = 1  =>  u >= 0.5 ;  A_i = 0  =>  u <= 0
            r1 = Ai.copy(); r1[np.arange(nv), idxA] = -(m / 2.0 + 0.5)      # u - (m/2+.5)A >= -m/2 - u0 ...
            lo1 = -m / 2.0 - u0                                              # u0+dcnt x - (m/2+.5)A >= -m/2
            r2 = Ai.copy(); r2[np.arange(nv), idxA] = -(m / 2.0)             # u0+dcnt x - (m/2)A <= 0
            hi2 = -u0
            # B_i = 1 => u >= 0 ; B_i = 0 => u <= -0.5
            r3 = Bi.copy(); r3[np.arange(nv), idxB] = -(m / 2.0)             # u - (m/2)B >= -m/2
            lo3 = -m / 2.0 - u0
            r4 = Bi.copy(); r4[np.arange(nv), idxB] = -(m / 2.0 + 0.5)       # u - (m/2+.5)B <= -.5
            hi4 = -0.5 - u0
            rAB = np.zeros((nv, nvar)); rAB[np.arange(nv), idxA] = 1; rAB[np.arange(nv), idxB] = -1  # A<=B
            cons += [LinearConstraint(csr_matrix(r1), lo1, np.inf),
                     LinearConstraint(csr_matrix(r2), -np.inf, hi2),
                     LinearConstraint(csr_matrix(r3), lo3, np.inf),
                     LinearConstraint(csr_matrix(r4), -np.inf, hi4),
                     LinearConstraint(csr_matrix(rAB), -np.inf, 0.0)]
            # margins: C_t - C_r >= 0.5
            nfix = (n - 1) - nv
            mrows = np.zeros((R, nvar)); mlo = np.zeros(R)
            ct_row = np.zeros(nvar); ct_row[idxA] = 0.5; ct_row[idxB] = 0.5
            for q, r in enumerate(riv):
                mrows[q] = ct_row
                if r in pos_in_var:
                    p_ = pos_in_var[r]
                    # C_r = c0_r + 1 - .5(A_r+B_r)
                    mrows[q, idxA[p_]] += 0.5; mrows[q, idxB[p_]] += 0.5
                    mlo[q] = 0.5 + c0[r] + 1.0 - nfix
                else:
                    mlo[q] = 0.5 + c0[r] - nfix
            cons.append(LinearConstraint(csr_matrix(mrows), mlo, np.inf))
        c = np.zeros(nvar); c[:V] = obj_x
        integrality = np.ones(nvar)
        ub = np.ones(nvar)
        remaining = max(5.0, t_start_limit - (time.time() - t0))
        res = milp(c, constraints=cons, integrality=integrality, bounds=Bounds(np.zeros(nvar), ub),
                   options=dict(time_limit=remaining, mip_rel_gap=1e-8, disp=False))
        if res.x is None:
            if res.status == 2 or res.status == 1 and False:
                return dict(first0=False, value=INF, plan={}, status="infeasible", gap=0.0)
            return dict(first0=False, value=INF, plan={}, status="nosol:%d" % res.status, gap=np.nan)
        x = np.round(res.x[:V])
        row = S[t].copy()
        plan = {}
        for j in range(m):
            sel = np.where(x[off[j]:off[j + 1]] > 0.5)[0]
            if len(sel):
                row[j] = lv[j][sel[0]]
                plan[j] = float(row[j])
        a2 = agg_with_row(board, t, row, rule)
        viol = np.where(a2[others] >= a2[t] - 1e-12)[0]
        if len(viol) == 0:
            val = (float(sum(plan[j] - S[t, j] for j in plan)) if mode == "cost" else
                   float(sum((plan[j] - S[t, j]) ** 2 for j in plan)) if mode == "cost2" else float(len(plan)))
            gap = float(getattr(res, "mip_gap", 0.0) or 0.0)
            return dict(first0=False, value=val, plan=plan, status=("thinned_ub" if (max_levels is not None and mode in ("cost", "cost2")) else
                                                       ("optimal" if res.status == 0 else "timelimit")),
                        gap=gap, dual=float(getattr(res, "mip_dual_bound", np.nan)))
        # add most dangerous violated rivals
        viol_r = others[viol]
        viol_r = viol_r[np.argsort(-a2[viol_r])]
        new = [int(r) for r in viol_r if int(r) not in active][:20]
        if not new:
            return dict(first0=False, value=INF, plan={}, status="stuck", gap=np.nan)
        active += new
    return dict(first0=False, value=INF, plan={}, status="max_rounds", gap=np.nan)


def solve(board, t, rule, cap=100.0, mode="cost", g=None, **kw):
    if rule in ORDINAL:
        return solve_ordinal(board, t, rule, cap, mode, g, **kw)
    return solve_cardinal(board, t, rule, cap, mode, g)


def verify_plan(board, t, rule, plan):
    row = board.S[t].copy()
    for j, v in plan.items():
        row[j] = v
    return first_strict(board, t, row, rule)


# =========================================================================
# brute-force reference (tests only)
# =========================================================================
def brute(board, t, rule, cap, mode, g=None, grid=None):
    """Exhaustive reference.  Ordinal rules: levels just above other models' scores (+ cap).
    Cardinal rules: pass `grid` (array of allowed gains incl. 0) to enumerate gains on a grid."""
    S, m = board.S, board.m
    cap = np.broadcast_to(np.asarray(cap, float), (m,))
    opts = []
    for j in range(m):
        if grid is not None:
            gains = np.asarray(grid, float)
            if g is not None:
                gains = gains[gains <= np.broadcast_to(np.asarray(g, float), (m,))[j] + 1e-12]
            lv = S[t, j] + gains
            lv = lv[lv <= cap[j] + 1e-12]
        else:
            others = np.delete(S[:, j], t)
            lv = np.unique(np.concatenate([[S[t, j]],
                                           np.minimum(others[others >= S[t, j]] + EPS, cap[j])]))
            lv = lv[lv >= S[t, j]]
            if g is not None:
                gj = float(np.broadcast_to(np.asarray(g, float), (m,))[j])
                lv = np.unique(np.concatenate([[S[t, j]], lv[lv <= S[t, j] + gj + 1e-12],
                                               [min(S[t, j] + gj, cap[j])]]))
        opts.append(lv)
    best = INF
    for combo in itertools.product(*opts):
        row = np.array(combo)
        v = (float(np.sum(row - S[t])) if mode == "cost" else float(np.sum((row - S[t]) ** 2)) if mode == "cost2"
             else float(np.sum(row > S[t] + 1e-12)))
        if v >= best:
            continue
        if first_strict(board, t, row, rule):
            best = v
    return best
