"""Minimum targeted investment to rank first under an aggregation rule.

Setting.  S is an (n x m) score matrix (rows models, columns tasks, higher is better, points 0-100).
A developer owns target model t and may raise its scores: s'_tj = s_tj + D_j with 0 <= D_j <= cap_j - s_tj.
No other model changes and there is no spillover between tasks.  Cost = sum_j D_j (points) unless stated.
"First" means a strictly higher aggregate than every other model.  Costs are *infima*: the target has to
exceed (not just tie) a rival level, so solvers return the cost of reaching that level and `apply_plan`
adds a tiny EPS to every raised score so that the result can be re-verified with strict comparisons.

Rules (all use ties-against-the-target conventions described per rule):
  mean      weighted arithmetic mean, weights w (uniform, pooled-by-#questions, or 1/std)
  geo       geometric mean of max(score, FLOOR)
  min       worst task
  median    lower median (order statistic ceil(m/2))
  borda     sum over tasks of #models beaten (ties count 1/2)
  wins      number of tasks on which the model has the (co-)highest score
  condorcet target beats every rival on a strict majority of tasks
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix, csr_matrix

EPS = 1e-7
FLOOR = 0.1
INF = float("inf")

# --------------------------------------------------------------------------- aggregation (verification)
def agg_scores(S, rule, w=None):
    """Aggregate score of every model (higher is better) for the score-based rules."""
    if rule == "mean":
        w = np.ones(S.shape[1]) if w is None else w
        return S @ (w / w.sum())
    if rule == "geo":
        return np.log(np.maximum(S, FLOOR)).mean(1)
    if rule == "min":
        return S.min(1)
    if rule == "median":
        m = S.shape[1]
        return np.sort(S, axis=1)[:, (m + 1) // 2 - 1]       # lower median: order statistic ceil(m/2)
    raise ValueError(rule)

def borda_points(S):
    """points[i] = sum_j (#models with lower score + 0.5 * #other models with equal score)."""
    n, m = S.shape
    P = np.zeros(n)
    for j in range(m):
        c = S[:, j]
        lo = (c[:, None] > c[None, :]).sum(1)
        eq = (c[:, None] == c[None, :]).sum(1) - 1
        P += lo + 0.5 * eq
    return P

def win_counts(S):
    return (S == S.max(0, keepdims=True)).sum(1)

def condorcet_winner(S):
    """index of the Condorcet winner (strict majority of tasks against every other model) or -1."""
    n, m = S.shape
    for i in range(n):
        beat = (S[i][None, :] > S).sum(1) > m // 2           # i beats each model (itself: False)
        if beat.sum() == n - 1: return i
    return -1

def is_first(S, t, rule, w=None):
    """strictly first under `rule`?"""
    if rule == "condorcet":
        return condorcet_winner(S) == t
    if rule == "borda":
        a = borda_points(S)
    elif rule == "wins":
        a = win_counts(S).astype(float)
    else:
        a = agg_scores(S, rule, w)
    o = np.delete(a, t)
    return bool(a[t] > o.max() + 1e-12)

def is_first_row(S, t, row, rule, w=None, P_full=None):
    """is_first after replacing the target's scores by `row`; Borda in O(nm) given P_full = borda_points(S)."""
    if rule != "borda" or P_full is None:
        S2 = S.copy(); S2[t] = row
        return is_first(S2, t, rule, w)
    s = S[t]
    # points of rival r without the target = P_full[r] - target's contribution; add the new contribution
    old = (s[None, :] < S).sum(1) + 0.5 * (S == s[None, :]).sum(1)
    new = (row[None, :] < S).sum(1) + 0.5 * (S == row[None, :]).sum(1)
    Pr = np.delete(P_full - old + new, t)
    Sr = np.delete(S, t, 0)
    Pt = ((Sr < row[None, :]).sum(0) + 0.5 * (Sr == row[None, :]).sum(0)).sum()
    return bool(Pt > Pr.max() + 1e-12)

def ranking_scores(S, rule, w=None):
    """aggregate used to rank every model (condorcet: Copeland score = #models beaten head to head)."""
    if rule == "borda": return borda_points(S)
    if rule == "wins": return win_counts(S).astype(float)
    if rule == "condorcet":
        n, m = S.shape
        out = np.zeros(n)
        for i in range(n):
            out[i] = ((S[i][None, :] > S).sum(1) > m // 2).sum()
        return out
    return agg_scores(S, rule, w)

# --------------------------------------------------------------------------- plans
class Plan:
    """result of a solver: cost (infimum, points), breadth, level per task (np.nan = untouched)."""
    def __init__(self, cost, levels=None, feasible=True, note=""):
        self.cost, self.levels, self.feasible, self.note = cost, levels, feasible, note
    @property
    def breadth(self):
        return 0 if self.levels is None else int(np.sum(~np.isnan(self.levels)))
    def __repr__(self):
        return f"Plan(cost={self.cost:.4f}, breadth={self.breadth}, feasible={self.feasible})"

def infeasible(note=""):
    return Plan(INF, None, False, note)

def apply_plan(S, t, plan):
    S2 = S.copy()
    if plan.levels is not None:
        lv = plan.levels
        for j in range(S.shape[1]):
            if not np.isnan(lv[j]):
                S2[t, j] = max(S2[t, j], lv[j] + EPS)
    return S2

def verify(S, t, plan, rule, w=None, cap=None, P_full=None, cost_pow=1.0):
    """independent check: apply plan with EPS, recompute leaderboard, target must be strictly first;
    all raised scores must respect the ceiling; reported cost must equal the sum of raises (up to EPS*m)."""
    if not plan.feasible:
        return True
    S2 = apply_plan(S, t, plan)
    ok = is_first_row(S, t, S2[t], rule, w, P_full)
    if cap is not None:
        ok &= bool(np.all(S2[t] <= np.maximum(_caps(S, cap), S[t]) + 2 * EPS))
    inc = ((S2[t] - S[t]) ** cost_pow).sum()
    ok &= abs(inc - plan.cost) <= 2 * EPS * S.shape[1] * max(1.0, cost_pow * 100.0 ** (cost_pow - 1)) + 1e-9
    return bool(ok)

def _rivals(S, t):
    return np.delete(np.arange(S.shape[0]), t)

def _caps(S, cap):
    """cap: scalar, vector, or 'best' (best observed score on each task, over all models)."""
    if isinstance(cap, str) and cap == "best":
        return S.max(0)
    return np.broadcast_to(np.asarray(cap, float), (S.shape[1],)).copy()

# --------------------------------------------------------------------------- mean (weighted)
def solve_mean(S, t, cap=100.0, w=None, k=None):
    """exact min cost under the (weighted) mean; k = max number of tasks (None = unrestricted)."""
    n, m = S.shape
    w = np.ones(m) if w is None else np.asarray(w, float)
    w = w / w.sum()
    c = _caps(S, cap)
    h = np.maximum(c - S[t], 0.0)
    F = S @ w
    gap = F[_rivals(S, t)].max() - F[t]
    if gap <= 0: return Plan(0.0, np.full(m, np.nan))
    if k is None:
        order = np.argsort(-w)          # fractional knapsack: best gain per point first
        need, D = gap, np.zeros(m)
        for j in order:
            if w[j] <= 0 or h[j] <= 0: continue
            d = min(h[j], need / w[j]); D[j] = d; need -= w[j] * d
            if need <= 1e-15: break
        if need > 1e-12: return infeasible("mean: ceilings too low")
        lv = np.where(D > 0, S[t] + D, np.nan)
        return Plan(float(D.sum()), lv)
    # cardinality-constrained: MILP  min sum D  s.t. sum w D >= gap, D <= h y, sum y <= k
    cost = np.r_[np.ones(m), np.zeros(m)]
    A = lil_matrix((2, 2 * m))
    A[0, :m] = w
    A[1, m:] = 1
    cons = [LinearConstraint(csr_matrix(A), [gap, 0], [np.inf, k])]
    B = lil_matrix((m, 2 * m))
    for j in range(m):
        B[j, j] = 1; B[j, m + j] = -h[j]
    cons.append(LinearConstraint(csr_matrix(B), -np.inf, 0))
    res = milp(cost, constraints=cons, integrality=np.r_[np.zeros(m), np.ones(m)],
               bounds=Bounds(np.zeros(2 * m), np.r_[h, np.ones(m)]))
    if res.status != 0: return infeasible("mean: no plan within k tasks")
    D = res.x[:m]; D[D < 1e-12] = 0
    return Plan(float(D.sum()), np.where(D > 0, S[t] + D, np.nan))

# --------------------------------------------------------------------------- geometric mean / min (concave)
def _waterfill(s, c, L):
    return np.minimum(c, np.maximum(s, L))

def solve_geo(S, t, cap=100.0, k=None):
    """exact min cost under the geometric mean (water-filling).  k: raise only the k tasks with
    the largest log-gain potential (exact when the ceiling is common to all tasks)."""
    n, m = S.shape
    c = _caps(S, cap)
    Lg = np.log(np.maximum(S, FLOOR)).sum(1)
    T = Lg[_rivals(S, t)].max()
    s = S[t].copy()
    if Lg[t] >= T: return Plan(0.0, np.full(m, np.nan))
    pot = np.log(np.maximum(c, FLOOR)) - np.log(np.maximum(s, FLOOR))
    pot = np.maximum(pot, 0)
    idx = np.arange(m)
    if k is not None:
        idx = np.argsort(-pot)[:k]
    mask = np.zeros(m, bool); mask[idx] = True
    val = lambda L: np.log(np.maximum(np.where(mask, _waterfill(s, c, L), s), FLOOR)).sum()
    if val(c.max()) < T - 1e-12: return infeasible("geo: ceilings too low")
    lo, hi = 0.0, c.max()
    for _ in range(200):
        mid = (lo + hi) / 2
        if val(mid) >= T: hi = mid
        else: lo = mid
    s2 = np.where(mask, _waterfill(s, c, hi), s)
    D = s2 - s
    D[D < 1e-12] = 0
    return Plan(float(D.sum()), np.where(D > 0, s + D, np.nan))

def solve_min(S, t, cap=100.0):
    n, m = S.shape
    c = _caps(S, cap)
    theta = S.min(1)[_rivals(S, t)].max()
    s = S[t]
    if s.min() > theta: return Plan(0.0, np.full(m, np.nan))
    low = s <= theta                       # a task exactly at theta still needs a (zero-cost, +EPS) raise
    if np.any(c[low] < theta): return infeasible("min: ceilings too low")
    D = np.where(low, theta - s, 0.0)
    return Plan(float(D.sum()), np.where(low, theta, np.nan))

# --------------------------------------------------------------------------- median
def solve_median(S, t, cap=100.0, cost_pow=1.0):
    """exact: lower median > rival lower median needs h = floor(m/2)+1 tasks at/above theta.
    cost_pow = 1 (points) or p>1 (convex per-task cost D^p); cheapest tasks are the same either way."""
    n, m = S.shape
    c = _caps(S, cap)
    med = agg_scores(S, "median")
    theta = med[_rivals(S, t)].max()
    if med[t] > theta: return Plan(0.0, np.full(m, np.nan))
    s = S[t]
    h = m // 2 + 1
    have = int((s > theta).sum())
    need = h - have
    cand = np.where((s <= theta) & (c >= theta))[0]
    if len(cand) < need: return infeasible("median: ceilings too low")
    g = theta - s[cand]
    pick = cand[np.argsort(g)[:need]]
    lv = np.full(m, np.nan); lv[pick] = theta
    return Plan(float(((theta - s[pick]) ** cost_pow).sum()) if cost_pow != 1 else float((theta - s[pick]).sum()), lv)

# --------------------------------------------------------------------------- rank-based rules via MILP over landing levels
def _level_milp(S, t, rule, cap=100.0, k=None, objective="cost", max_levels=None, time_limit=120, cost_pow=1.0):
    """rank-based rules.  For each task j the target either stays (q=0) or lands on one level
    equal to the score of some rival (q>=1), beating every rival whose score <= level.
    objective: 'cost' (min total points), 'breadth' (min number of raised tasks).
    The target's final aggregate must be strictly above every rival's recomputed aggregate."""
    n, m = S.shape
    c = _caps(S, cap)
    riv = _rivals(S, t)
    s = S[t]
    Sr = S[riv]; nr = len(riv)
    maj = m // 2 + 1

    # ---- baseline quantities
    if rule == "borda":
        P = borda_points(S)
        Pt, Pr = P[t], P[riv]
        crit = Pr > Pt - 0.5 + 1e-9      # rivals that can block
        if not crit.any(): return Plan(0.0, np.full(m, np.nan))
    elif rule == "wins":
        W = win_counts(S)
        Wt, Wr = W[t], W[riv]
        if Wt > Wr.max(): return Plan(0.0, np.full(m, np.nan))
    elif rule == "condorcet":
        beat0 = (s[None, :] > Sr).sum(1)
        crit = beat0 < maj
        if not crit.any(): return Plan(0.0, np.full(m, np.nan))

    # ---- candidate levels per task
    M = Sr.max(0)                         # best rival score on each task
    levels = []
    for j in range(m):
        if rule == "wins":
            cand = np.array([M[j]]) if (s[j] <= M[j] <= c[j]) else np.array([])
        else:
            vals = Sr[:, j]
            if rule == "condorcet":
                vals = Sr[crit, j]
            cand = np.unique(vals[(vals >= s[j]) & (vals <= c[j])])
        if max_levels is not None and len(cand) > max_levels:
            cand = np.unique(np.quantile(cand, np.linspace(0, 1, max_levels), method="nearest"))
        levels.append(cand)
    # variable layout: z[j][q], q=0 is "stay"
    offs, tot = [], 0
    for j in range(m):
        offs.append(tot); tot += 1 + len(levels[j])
    rows, rhs_lo, rhs_hi = [], [], []
    cost = np.zeros(tot); stay = np.zeros(tot)
    # one-level-per-task constraints
    A_one = lil_matrix((m, tot))
    for j in range(m):
        for q in range(1 + len(levels[j])): A_one[j, offs[j] + q] = 1
        for q, L in enumerate(levels[j]): cost[offs[j] + 1 + q] = (L - s[j]) ** cost_pow
        stay[offs[j]] = 1
    cons = [LinearConstraint(csr_matrix(A_one), np.ones(m), np.ones(m))]
    if k is not None:
        A_k = lil_matrix((1, tot))
        for j in range(m):
            for q in range(1, 1 + len(levels[j])): A_k[0, offs[j] + q] = 1
        cons.append(LinearConstraint(csr_matrix(A_k), 0, k))

    if rule == "condorcet":
        ridx = np.where(crit)[0]
        A = lil_matrix((len(ridx), tot))
        for a, r in enumerate(ridx):
            const = beat0[r]
            for j in range(m):
                if s[j] > Sr[r, j]: pass   # already counted in beat0 through stay
                for q, L in enumerate(levels[j]):
                    gain = (1 if L >= Sr[r, j] else 0) - (1 if s[j] > Sr[r, j] else 0)
                    if gain: A[a, offs[j] + 1 + q] = gain
            # rhs: beat0 + sum gains >= maj
        lo = maj - beat0[ridx]
        cons.append(LinearConstraint(csr_matrix(A), lo, np.inf))
    elif rule == "wins":
        # target wins task j iff (stay and s_j>=M_j) or raised to M_j.  rival wins reduced when target strictly above M_j.
        top = S.max(0)                                 # includes target
        coW = (Sr == top[None, :])                     # rival co-winner on j
        # target win indicator u_j and 'kills' indicator v_j (target strictly above everyone after the plan)
        v_stay = (s > M)                                # strictly above already
        u_stay = (s >= M)
        rows_idx = np.where(np.ones(nr, bool))[0]
        # constraint for each rival r:  sum_j u_j - (W_r - sum_j coW[r,j] v_j) >= 1
        A = lil_matrix((nr, tot)); lo = np.zeros(nr)
        for a in range(nr):
            const = 0.0
            for j in range(m):
                # stay option contributes u_stay and coW*v_stay ; raised option (level M_j) contributes 1 and coW
                cs = u_stay[j] + coW[a, j] * v_stay[j]
                cr = 1 + coW[a, j]
                const_term = cs
                # express as cs*(z0) + cr*(sum z_q) = cs + (cr - cs)*(1 - z0)
                const += cs
                for q in range(len(levels[j])):
                    if cr - cs: A[a, offs[j] + 1 + q] = cr - cs
            lo[a] = 1 + Wr[a] - const
        # kills only matter for co-winners among rivals: coW already encodes; rival win count after = W_r - coW*v
        cons.append(LinearConstraint(csr_matrix(A), lo, np.inf))
    elif rule == "borda":
        ridx = np.where(crit)[0]
        A = lil_matrix((len(ridx), tot)); lo = np.zeros(len(ridx))
        # target points on task j at level q: #rivals with score <= L (q>=1)  ;  stay: #rivals < s + 0.5 #ties
        tp_stay = np.array([(Sr[:, j] < s[j]).sum() + 0.5 * (Sr[:, j] == s[j]).sum() for j in range(m)])
        for a, r in enumerate(ridx):
            const = Pt - Pr[r]
            for j in range(m):
                # rival r's loss on j when target is raised to level L: 1 if Sr>s, 0.5 if tie, only if L >= Sr[r,j]
                for q, L in enumerate(levels[j]):
                    tp = (Sr[:, j] <= L).sum()
                    d_t = tp - tp_stay[j]
                    d_r = (1.0 if Sr[r, j] > s[j] else (0.5 if Sr[r, j] == s[j] else 0.0)) if L >= Sr[r, j] else 0.0
                    if d_t + d_r: A[a, offs[j] + 1 + q] = d_t + d_r
            lo[a] = 0.5 - const
        cons.append(LinearConstraint(csr_matrix(A), lo, np.inf))

    if objective == "cost":
        obj = cost
    else:
        obj = np.zeros(tot) + (1 - stay)
        obj = obj + 1e-6 * cost / max(1.0, cost.max())      # tie-break towards cheaper plans
    res = milp(obj, constraints=cons, integrality=np.ones(tot), bounds=Bounds(np.zeros(tot), np.ones(tot)),
               options={"time_limit": time_limit, "mip_rel_gap": 1e-9})
    if res.status == 2 or res.x is None:
        return infeasible(f"{rule}: infeasible")
    if res.status != 0:
        return Plan(INF, None, False, f"UNSOLVED {rule}: solver status {res.status}")
    z = res.x
    lv = np.full(m, np.nan)
    for j in range(m):
        for q, L in enumerate(levels[j]):
            if z[offs[j] + 1 + q] > 0.5: lv[j] = L
    return Plan(float(np.nansum(np.where(np.isnan(lv), 0, (lv - s) ** cost_pow))), lv)

def solve_rank(S, t, rule, cap=100.0, k=None, objective="cost", **kw):
    return _level_milp(S, t, rule, cap=cap, k=k, objective=objective, **kw)

# --------------------------------------------------------------------------- dispatcher
def solve(S, t, rule, cap=100.0, w=None, k=None, **kw):
    if rule == "mean": return solve_mean(S, t, cap, w, k)
    if rule == "geo": return solve_geo(S, t, cap, k)
    if rule == "min":
        return solve_min(S, t, cap)
    if rule == "median": return solve_median(S, t, cap)
    if rule in ("borda", "wins", "condorcet"): return solve_rank(S, t, rule, cap, k, **kw)
    raise ValueError(rule)

def min_breadth(S, t, rule, cap=100.0, w=None, **kw):
    """smallest number of tasks that must be raised (cost unrestricted); inf if first place is unreachable."""
    n, m = S.shape
    c = _caps(S, cap)
    if rule == "mean":
        w = np.ones(m) if w is None else np.asarray(w, float); w = w / w.sum()
        F = S @ w; gap = F[_rivals(S, t)].max() - F[t]
        if gap <= 0: return 0
        gains = np.sort(w * np.maximum(c - S[t], 0))[::-1].cumsum()
        ok = np.where(gains >= gap - 1e-12)[0]
        return int(ok[0] + 1) if len(ok) else INF
    if rule == "geo":
        Lg = np.log(np.maximum(S, FLOOR)).sum(1); T = Lg[_rivals(S, t)].max()
        if Lg[t] >= T: return 0
        pot = np.sort(np.maximum(np.log(np.maximum(c, FLOOR)) - np.log(np.maximum(S[t], FLOOR)), 0))[::-1].cumsum()
        ok = np.where(pot >= T - Lg[t] - 1e-12)[0]
        return int(ok[0] + 1) if len(ok) else INF
    if rule in ("min", "median"):
        p = solve(S, t, rule, cap)
        return INF if not p.feasible else p.breadth
    p = solve_rank(S, t, rule, cap, None, "breadth", **kw)
    return INF if not p.feasible else p.breadth

# --------------------------------------------------------------------------- convex (quadratic) cost: cost = sum_j D_j^2
def solve_quad(S, t, rule, cap=100.0, w=None, **kw):
    """exact minimum of sum_j D_j^2 (a convex per-task cost: the 10th point on a task costs more than the first).
    mean: KKT water-filling D_j = clip(lam w_j / 2, 0, h_j); geo (needs every raised score >= FLOOR): D_j(s_j + D_j) = lam/2
    clipped to the ceiling; min / median: the landing levels are fixed, the cheapest tasks are the same as for linear cost;
    borda / wins / condorcet: the level MILP with squared level costs."""
    n, m = S.shape
    c = _caps(S, cap); s = S[t]; h = np.maximum(c - s, 0.0)
    if rule == "mean":
        w = np.ones(m) if w is None else np.asarray(w, float); w = w / w.sum()
        F = S @ w; gap = F[_rivals(S, t)].max() - F[t]
        if gap <= 0: return Plan(0.0, np.full(m, np.nan))
        if (w * h).sum() < gap - 1e-12: return infeasible("mean: ceilings too low")
        D = lambda lam: np.minimum(h, lam * w / 2)
        lo, hi = 0.0, 1.0
        while (w * D(hi)).sum() < gap: hi *= 2
        for _ in range(200):
            mid = (lo + hi) / 2
            if (w * D(mid)).sum() >= gap: hi = mid
            else: lo = mid
        d = D(hi); d[d < 1e-12] = 0
        return Plan(float((d ** 2).sum()), np.where(d > 0, s + d, np.nan))
    if rule == "geo":
        Lg = np.log(np.maximum(S, FLOOR)).sum(1); T = Lg[_rivals(S, t)].max()
        if Lg[t] >= T: return Plan(0.0, np.full(m, np.nan))
        sb = np.maximum(s, FLOOR)
        D = lambda lam: np.minimum(h, (-sb + np.sqrt(sb ** 2 + 2 * lam)) / 2)
        val = lambda d: np.log(np.maximum(s + d, FLOOR)).sum()
        if val(h) < T - 1e-12: return infeasible("geo: ceilings too low")
        lo, hi = 0.0, 1.0
        while val(D(hi)) < T: hi *= 2
        for _ in range(200):
            mid = (lo + hi) / 2
            if val(D(mid)) >= T: hi = mid
            else: lo = mid
        d = D(hi); d[d < 1e-12] = 0
        return Plan(float((d ** 2).sum()), np.where(d > 0, s + d, np.nan))
    if rule == "min":
        p = solve_min(S, t, cap)
        if not p.feasible or p.levels is None: return p
        d = np.where(np.isnan(p.levels), 0.0, p.levels - s)
        return Plan(float((d ** 2).sum()), p.levels)
    if rule == "median":
        return solve_median(S, t, cap, cost_pow=2.0)
    return _level_milp(S, t, rule, cap=cap, cost_pow=2.0, **kw)
