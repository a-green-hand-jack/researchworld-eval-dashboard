"""Exact solvers for the cost-to-#1 problem.

Board: S (n x m) scores in points (0-100), target index t, per-task caps c (max gain), per-task cost
coefficients a (1 = raw points; 1/sd_j = field-SD currency), per-task resolution step (smallest score step).
Cost of an intervention delta (>=0, delta_j <= c_j) is sum_j a_j delta_j; breadth = #{j: delta_j>0}.
"Rank first": continuous rules need f(t') >= max_r f(r) + eps; integer rules (borda, plurality, copeland) need a
strictly larger value than every rival (a tie is not a win). Rivals do not move. Normalisers are frozen.
solve(...) returns (cost, delta) with cost=inf when infeasible within caps / breadth k.
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

INF = float("inf")
TL = 60.0  # seconds per MILP


# ---------------------------------------------------------------- rule values
def rule_weights(rule, m):
    """Sorted-position weights (ascending order) of an L-statistic rule."""
    w = np.zeros(m)
    if rule == "median":
        if m % 2:
            w[m // 2] = 1
        else:
            w[m // 2 - 1] = w[m // 2] = 0.5
    elif rule == "trimmed":
        q = int(0.2 * m)
        w[q:m - q] = 1.0 / (m - 2 * q)
    elif rule == "min":
        w[0] = 1
    else:
        raise ValueError(rule)
    return w


def cmp_ge(x, y):
    """1 if x>y, .5 if equal, 0 if x<y (broadcast)."""
    return (x > y) * 1.0 + (x == y) * 0.5


def values(S, rule, wvec=None):
    """Aggregate value of every model (rows of S). Integer rules return counts."""
    n, m = S.shape
    if rule == "wmean":
        return S @ wvec
    if rule in ("median", "trimmed", "min"):
        return np.sort(S, axis=1) @ rule_weights(rule, m)
    if rule == "borda":  # sum over tasks of #models beaten (ties 1/2)
        out = np.zeros(n)
        for j in range(m):
            col = S[:, j]
            out += cmp_ge(col[:, None], col[None, :]).sum(1) - 0.5  # remove self tie
        return out
    if rule == "plurality":  # tasks where the model is the unique maximum
        out = np.zeros(n)
        for j in range(m):
            col = S[:, j]
            mx = col.max()
            if (col == mx).sum() == 1:
                out[col.argmax()] += 1
        return out
    if rule == "copeland":
        W = np.zeros((n, n))
        for j in range(m):
            W += (S[:, j][:, None] > S[:, j][None, :])
        o = np.sign(W - W.T)
        return o.sum(1)
    raise ValueError(rule)


INTEGER_RULES = ("borda", "plurality", "copeland")


def is_first(S, t, rule, eps, wvec=None):
    v = values(S, rule, wvec)
    others = np.delete(v, t)
    if rule in INTEGER_RULES:
        return v[t] > others.max() + 1e-9
    return v[t] >= others.max() + eps - 1e-5


# ---------------------------------------------------------------- MILP helper
class Model:
    def __init__(self):
        self.lb, self.ub, self.integ, self.cost = [], [], [], []
        self.rows, self.rlb, self.rub = [], [], []

    def var(self, lb=0.0, ub=INF, integer=False, cost=0.0):
        self.lb.append(lb); self.ub.append(ub); self.integ.append(1 if integer else 0); self.cost.append(cost)
        return len(self.lb) - 1

    def con(self, coefs, lb=-INF, ub=INF):
        self.rows.append(coefs); self.rlb.append(lb); self.rub.append(ub)

    def solve(self, tl=TL):
        nv = len(self.lb)
        if nv == 0:
            class R: x = None; status = 2; fun = None
            return R()
        r, c, d = [], [], []
        for i, row in enumerate(self.rows):
            for j, v in row.items():
                r.append(i); c.append(j); d.append(v)
        A = coo_matrix((d, (r, c)), shape=(len(self.rows), nv)).tocsr()
        res = milp(np.array(self.cost), constraints=LinearConstraint(A, self.rlb, self.rub),
                   integrality=np.array(self.integ), bounds=Bounds(self.lb, self.ub),
                   options={"time_limit": tl, "mip_rel_gap": 1e-9})
        return res


def _ret(res, getdelta, nvar_delta):
    if res.x is None:
        return INF, None, res.status
    d = getdelta(res.x); d[d < 1e-5] = 0.0
    return float(res.fun), d, res.status


# ---------------------------------------------------------------- linear rules
def solve_linear(w, gap, caps, a, k):
    """min sum a_j d_j  s.t. sum w_j d_j >= gap, 0<=d_j<=caps_j, <=k tasks raised (w_j>=0)."""
    m = len(w)
    if gap <= 1e-12:
        return 0.0, np.zeros(m), 0
    if k >= m:  # fractional knapsack, closed form
        order = np.argsort(a / np.maximum(w, 1e-300))
        d = np.zeros(m); rem = gap
        for j in order:
            if w[j] <= 0 or caps[j] <= 0:
                continue
            take = min(caps[j], rem / w[j]); d[j] = take; rem -= take * w[j]
            if rem <= 1e-12:
                break
        if rem > 1e-9:
            return INF, None, 2
        return float(a @ d), d, 0
    M = Model()
    dv = [M.var(0, caps[j], cost=a[j]) for j in range(m)]
    yv = [M.var(0, 1, True) for _ in range(m)]
    for j in range(m):
        M.con({dv[j]: 1, yv[j]: -caps[j]}, ub=0)
    M.con({yv[j]: 1 for j in range(m)}, ub=k)
    M.con({dv[j]: w[j] for j in range(m)}, lb=gap)
    res = M.solve()
    return _ret(res, lambda x: x[:m].copy(), m)


# ---------------------------------------------------------------- minimum rule
def solve_min(s, theta, caps, a, k):
    need = np.maximum(0, theta - s)
    if np.any(need > caps + 1e-12) or (need > 0).sum() > k:
        return INF, None, 2
    return float(a @ need), need, 0


# ---------------------------------------------------------------- order-statistic rules (sorted MILP)
def solve_lstat(s, w, theta, caps, a, k):
    """min cost s.t. sum_p w_p z_p >= theta where z = sorted(s + d); big-M sorting network via assignment binaries."""
    m = len(s)
    cur = np.sort(s) @ w
    if cur >= theta - 1e-12:
        return 0.0, np.zeros(m), 0
    BIG = 101.0
    M = Model()
    d = [M.var(0, caps[j], cost=a[j]) for j in range(m)]
    y = [M.var(0, 1, True) for _ in range(m)]
    for j in range(m):
        M.con({d[j]: 1, y[j]: -caps[j]}, ub=0)
    M.con({y[j]: 1 for j in range(m)}, ub=k)
    z = [M.var(-1, BIG + 1) for _ in range(m)]
    pi = [[M.var(0, 1, True) for _ in range(m)] for _ in range(m)]  # pi[j][p]: task j sits at sorted position p
    for j in range(m):
        M.con({pi[j][p]: 1 for p in range(m)}, lb=1, ub=1)
    for p in range(m):
        M.con({pi[j][p]: 1 for j in range(m)}, lb=1, ub=1)
    for p in range(m - 1):
        M.con({z[p]: 1, z[p + 1]: -1}, ub=0)
    for p in range(m):
        for j in range(m):
            # z_p <= s_j + d_j + BIG(1-pi);  z_p >= s_j + d_j - BIG(1-pi)
            M.con({z[p]: 1, d[j]: -1, pi[j][p]: BIG}, ub=s[j] + BIG)
            M.con({z[p]: 1, d[j]: -1, pi[j][p]: -BIG}, lb=s[j] - BIG)
    M.con({z[p]: w[p] for p in range(m) if w[p] != 0}, lb=theta)
    res = M.solve()
    return _ret(res, lambda x: x[:m].copy(), m)



def solve_trimmed(s, theta, caps, a, k):
    """Trimmed mean (drop the q=int(.2m) lowest and highest). Exact MILP with two exact devices:
    high_q(y) = min_lam q*lam + sum (y_j-lam)^+  (LP, appears with the helpful sign) and an existential choice
    of the q-subset L standing for the lowest values (any L under-estimates the trimmed sum, the true lowest is exact)."""
    m = len(s); q = int(0.2 * m); h = m - 2 * q
    if np.sort(s)[q:m - q].sum() / h >= theta - 1e-12:
        return 0.0, np.zeros(m), 0
    T = theta * h
    M = Model()
    d = [M.var(0, caps[j], cost=a[j]) for j in range(m)]
    r = [M.var(0, 1, True) for _ in range(m)]
    for j in range(m):
        M.con({d[j]: 1, r[j]: -caps[j]}, ub=0)
    M.con({r[j]: 1 for j in range(m)}, ub=k)
    lam = M.var(0, 100.0)
    e = [M.var(0, 100.0) for _ in range(m)]
    l = [M.var(0, 1, True) for _ in range(m)]
    p = [M.var(0, 101.0) for _ in range(m)]
    M.con({l[j]: 1 for j in range(m)}, lb=q, ub=q)
    for j in range(m):
        M.con({e[j]: 1, d[j]: -1, lam: 1}, lb=s[j])            # e_j >= y_j - lam
        M.con({p[j]: 1, d[j]: -1, l[j]: -101.0}, lb=s[j] - 101.0)  # p_j >= y_j - 101(1-l_j)
    row = {d[j]: 1 for j in range(m)}
    row.update({lam: -q})
    for j in range(m):
        row[e[j]] = -1; row[p[j]] = -1
    M.con(row, lb=T - s.sum() - 1e-6)  # 1e-6 slack: tight equalities otherwise stall HiGHS (status 4)
    res = M.solve()
    return _ret(res, lambda x: x[:m].copy(), m)


# ---------------------------------------------------------------- rank / count rules
def _levels(S, t, j, caps, step, pool, ties):
    """Candidate target levels on task j above s_tj (ascending): s_qj (tie, if ties) and s_qj+step_j for q in pool."""
    s0 = S[t, j]; top = min(s0 + caps[j], 100.0)
    cand = S[pool, j] + step[j]
    if ties:
        cand = np.concatenate([cand, S[pool, j]])
    cand = np.unique(cand[(cand > s0 + 1e-12) & (cand <= top + 1e-12)])
    return cand


def solve_borda(S, t, caps, a, step, k):
    n, m = S.shape
    v = values(S, "borda")
    riv = np.array([r for r in range(n) if r != t and v[r] >= v[t] - 1e-9])
    if len(riv) == 0:
        return 0.0, np.zeros(m), 0
    others = np.array([q for q in range(n) if q != t])
    M = Model(); dv = []; zs = []  # z chain per task
    D0 = (v[t] - v[riv])  # current lead (<=0)
    rows = [dict() for _ in riv]
    yv = []
    delta_terms = []
    for j in range(m):
        lv = _levels(S, t, j, caps, step, others, True)
        prev = S[t, j]
        pc = cmp_ge(prev, S[riv, j])  # t vs riv
        pall = cmp_ge(prev, S[others, j]).sum()
        chain = []
        for L in lv:
            c_all = cmp_ge(L, S[others, j]).sum()
            c_r = cmp_ge(L, S[riv, j])
            # increment of D_r = (gain of t vs all) + (loss of r vs t) ; pair (t,r) counted twice
            inc = (c_all - pall) + (c_r - pc)
            zi = M.var(0, 1, True, cost=a[j] * (L - prev))
            chain.append((zi, L, inc, prev)); prev, pall, pc = L, c_all, c_r
        for idx, (zi, L, inc, pv) in enumerate(chain):
            if idx > 0:
                M.con({zi: 1, chain[idx - 1][0]: -1}, ub=0)
            for ri in range(len(riv)):
                if inc[ri] != 0:
                    rows[ri][zi] = rows[ri].get(zi, 0) + inc[ri]
        if chain:
            yv.append(chain[0][0])
        zs.append(chain)
    for ri in range(len(riv)):
        M.con(rows[ri], lb=0.5 - D0[ri])
    if k < m:
        M.con({zc[0][0]: 1 for zc in zs if zc}, ub=k)
    res = M.solve()
    def getd(x):
        d = np.zeros(m)
        for j, ch in enumerate(zs):
            for zi, L, inc, pv in ch:
                if x[zi] > 0.5:
                    d[j] = L - S[t, j]
        return d
    return _ret(res, getd, m)


def solve_plurality(S, t, caps, a, step, k):
    n, m = S.shape
    v = values(S, "plurality")
    others = np.array([q for q in range(n) if q != t])
    M_ = S[others].max(0)
    top_owner = np.full(m, -1)
    for j in range(m):  # unique top of the full board (the target itself may hold it)
        c = S[:, j]
        if (c == c.max()).sum() == 1:
            top_owner[j] = c.argmax()
    # target already holds some tasks uniquely
    own = np.array([values(S, "plurality")[t]])[0]
    need_cost = np.zeros(m); can = np.zeros(m, bool)
    for j in range(m):
        if S[t, j] > M_[j]:
            need_cost[j] = 0; can[j] = True
        else:
            dj = M_[j] + step[j] - S[t, j]
            if dj <= caps[j] + 1e-12 and S[t, j] + dj <= 100 + 1e-9:
                need_cost[j] = dj; can[j] = True
    rivals = [r for r in others if v[r] >= v[t]]
    if len(rivals) == 0:
        return 0.0, np.zeros(m), 0
    tie_cost = np.zeros(m); can_tie = np.zeros(m, bool)  # lift to a tie with the unique top: removes its owner's win, wins nothing
    for j in range(m):
        if top_owner[j] >= 0 and S[t, j] < M_[j]:
            dj = M_[j] - S[t, j]
            if dj <= caps[j] + 1e-12:
                tie_cost[j] = dj; can_tie[j] = True
    rivals = [r for r in others if v[r] >= v[t]]
    if len(rivals) == 0:
        return 0.0, np.zeros(m), 0
    Mod = Model()
    x = [Mod.var(0, 1, True, cost=a[j] * need_cost[j]) if can[j] else None for j in range(m)]
    u = [Mod.var(0, 1, True, cost=a[j] * tie_cost[j]) if can_tie[j] else None for j in range(m)]
    for j in range(m):
        if x[j] is not None and S[t, j] > M_[j]:
            Mod.lb[x[j]] = 1  # already won, free
        if x[j] is not None and u[j] is not None:
            Mod.con({x[j]: 1, u[j]: 1}, ub=1)
    # target wins P = sum x_j. Rival r keeps P_r - #{j owned by r that the target wins or ties}
    for r in rivals:
        row = {}
        for j in range(m):
            own = 1 if top_owner[j] == r else 0
            if x[j] is not None:
                row[x[j]] = 1 + own
            if u[j] is not None and own:
                row[u[j]] = 1
        Mod.con(row, lb=v[r] + 1)
    Mod.con({**{x[j]: 1 for j in range(m) if x[j] is not None and need_cost[j] > 0},
             **{u[j]: 1 for j in range(m) if u[j] is not None}}, ub=k)
    res = Mod.solve()
    def getd(xx):
        d = np.zeros(m)
        for j in range(m):
            if x[j] is not None and xx[x[j]] > 0.5:
                d[j] = need_cost[j]
            if u[j] is not None and xx[u[j]] > 0.5:
                d[j] = tie_cost[j]
        return d
    return _ret(res, getd, m)


def solve_copeland(S, t, caps, a, step, k):
    n, m = S.shape
    Wm = np.zeros((n, n))
    for j in range(m):
        Wm += (S[:, j][:, None] > S[:, j][None, :])
    o = np.sign(Wm - Wm.T)  # o[i,q]: outcome of i vs q
    C = o.sum(1)
    riv = [r for r in range(n) if r != t and C[r] >= C[t]]
    if not riv:
        return 0.0, np.zeros(m), 0
    free = [q for q in range(n) if q != t and o[t, q] <= 0]  # pairs that may still change (others stay +1)
    const_plus = (n - 1) - len(free)
    K = {r: (o[r].sum() - o[r, t]) for r in riv}  # sum_{q != t} o_q(r)
    pool = np.array(free)
    Mod = Model()
    chains = []
    Dq = {q: Wm[t, q] - Wm[q, t] for q in free}
    Dexpr = {q: {} for q in free}
    for j in range(m):
        lv = _levels(S, t, j, caps, step, pool, True) if len(pool) else np.array([])
        prev = S[t, j]; ch = []
        g_prev = np.sign(prev - S[pool, j]) if len(pool) else None
        for L in lv:
            zi = Mod.var(0, 1, True, cost=a[j] * (L - prev))
            g = np.sign(L - S[pool, j])
            inc = g - g_prev
            if ch:
                Mod.con({zi: 1, ch[-1][0]: -1}, ub=0)
            for qi, q in enumerate(free):
                if inc[qi] != 0:
                    Dexpr[q][zi] = Dexpr[q].get(zi, 0) + inc[qi]
            ch.append((zi, L)); prev, g_prev = L, g
        chains.append(ch)
    BM = m + 2
    bp, bm = {}, {}
    for q in free:
        bp[q] = Mod.var(0, 1, True); bm[q] = Mod.var(0, 1, True)
        Mod.con({bp[q]: 1, bm[q]: 1}, ub=1)
        # D = D0 + sum inc*z
        e = Dexpr[q]; D0 = Dq[q]
        Mod.con({**e, bp[q]: -BM}, lb=1 - D0 - BM)                     # D >= 1 - BM(1-bp)
        Mod.con({**e, bm[q]: BM}, ub=-1 - D0 + BM)                      # D <= -1 + BM(1-bm)
        Mod.con({**e, bm[q]: BM}, lb=-D0)                              # D >= -m*bm  ->  D0+sum >= -m bm
    for r in riv:
        row = {}
        for q in free:
            row[bp[q]] = row.get(bp[q], 0) + 1; row[bm[q]] = row.get(bm[q], 0) - 1
        if r in bp:
            row[bp[r]] = row.get(bp[r], 0) + 1; row[bm[r]] = row.get(bm[r], 0) - 1
            lb = 1 + K[r] - const_plus
        else:  # r is already beaten (cannot occur: riv has C[r]>=C[t] but o[t,r]=1) -> pair constant
            lb = 1 + K[r] - const_plus - 1
        Mod.con(row, lb=lb)
    if k < m:
        Mod.con({ch[0][0]: 1 for ch in chains if ch}, ub=k)
    res = Mod.solve()
    def getd(x):
        d = np.zeros(m)
        for j, ch in enumerate(chains):
            for zi, L in ch:
                if x[zi] > 0.5:
                    d[j] = L - S[t, j]
        return d
    return _ret(res, getd, m)


# ---------------------------------------------------------------- dispatcher
def solve(S, t, rule, k, caps, a, step, eps, wvec=None):
    """Return (cost, delta, status). S in points. wvec: weights of the linear rule ('wmean')."""
    n, m = S.shape
    caps = np.minimum(caps, 100.0 - S[t])
    caps = np.maximum(caps, 0)
    if rule == "wmean":
        v = values(S, "wmean", wvec)
        gap = np.delete(v, t).max() + eps - v[t]
        return solve_linear(wvec, gap, caps, a, k)
    if rule == "min":
        w = rule_weights("min", m)
        v = values(S, "min"); theta = np.delete(v, t).max() + eps
        if v[t] >= theta - 1e-12:
            return 0.0, np.zeros(m), 0
        return solve_min(S[t], theta, caps, a, k)
    if rule in ("median", "trimmed"):
        w = rule_weights(rule, m)
        v = values(S, rule); theta = np.delete(v, t).max() + eps
        if rule == "median" and m % 2 == 1:
            return solve_median_odd(S[t], theta, caps, a, k)
        if rule == "trimmed":
            return solve_trimmed(S[t], theta, caps, a, k)
        return solve_lstat(S[t], w, theta, caps, a, k)
    if rule == "borda":
        return solve_borda(S, t, caps, a, step, k)
    if rule == "plurality":
        return solve_plurality(S, t, caps, a, step, k)
    if rule == "copeland":
        return solve_copeland(S, t, caps, a, step, k)
    raise ValueError(rule)


def solve_median_odd(s, theta, caps, a, k):
    """Closed form (odd m): need h=(m+1)/2 tasks with score >= theta; cheapest h deficits; breadth = #raised."""
    m = len(s); h = (m + 1) // 2
    have = int((s >= theta - 1e-12).sum())
    if have >= h:
        return 0.0, np.zeros(m), 0
    need = np.maximum(0, theta - s)
    ok = need <= caps + 1e-12
    cost = np.where(ok & (need > 0), a * need, INF)
    order = np.argsort(cost)
    take = h - have
    sel = [j for j in order if np.isfinite(cost[j])][:take]
    if len(sel) < take or take > k:
        return INF, None, 2
    d = np.zeros(m); d[sel] = need[sel]
    return float(a @ d), d, 0
