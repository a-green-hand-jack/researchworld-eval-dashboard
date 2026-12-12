"""Aggregation rules and the minimal targeted investment that lifts one model to first place.

Setting. A leaderboard is a matrix S (models x tasks). A target model g is fixed; the other
(rival) models are fixed. Targeted investment is an uplift d >= 0 on the target's score per task,
so the target's score becomes s'_t = min(cap, s_gt + d_t). The cost of an investment is its total
uplift, sum_t d_t, in score points; the breadth is the number of tasks with d_t > 0.

For each rule we compute the infimum of the cost over investments that put the target strictly
first (ties count against the target; the infimum is attained in the limit of an infinitesimal
margin eps, reported as the value without eps).
"""
import itertools

import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix

EPS = 1e-9
# HiGHS stops at a relative MIP gap of 1e-4 by default, which left mean-rank and plurality costs up to that gap above
# the minimum; the gap is set explicitly so the 0/1 solves are optimal to 1e-9.
MILP_OPTIONS = {"mip_rel_gap": 1e-9}


def ceilings(S, g, u=None, top=1.0):
    """Per-task ceiling on the target's score. top is the scale maximum (1 for accuracy);
    u, if given, is the largest uplift achievable on one task (the achievable-uplift assumption)."""
    T = S.shape[1]
    c = np.full(T, float(top))
    if u is not None:
        c = np.minimum(c, S[g] + float(u))
    return c


def _result(dvec, feasible):
    """(cost, breadth, feasible, uplift vector): cost = sum of uplifts, breadth = tasks with uplift > 0."""
    dvec = np.asarray(dvec, dtype=float)
    return float(dvec.sum()), int((dvec > 1e-12).sum()), bool(feasible), dvec


def competition_ranks(S):
    """Rank 1 = best; ties share the better rank (rank = 1 + #{k: s_k > s_m})."""
    M, T = S.shape
    R = np.empty_like(S, dtype=float)
    for t in range(T):
        col = S[:, t]
        R[:, t] = 1 + (col[None, :] > col[:, None]).sum(axis=1)
    return R


# ---------- rules that score a model by a single number ----------

def score_mean(S, w=None):
    """Weighted mean over tasks; w = None gives the unweighted (macro) mean."""
    T = S.shape[1]
    w = np.full(T, 1.0 / T) if w is None else np.asarray(w, dtype=float) / np.sum(w)
    return S @ w


def score_median(S):
    return np.median(S, axis=1)


def score_maximin(S):
    return S.min(axis=1)


def score_mean_rank(S):
    """Mean competition rank over tasks; lower is better, so returned negated for 'higher is better'."""
    return -competition_ranks(S).mean(axis=1)


def score_plurality(S):
    """Number of tasks on which the model has the best score; tied models share the win."""
    return (S == S.max(axis=0, keepdims=True)).sum(axis=1).astype(float)


def score_win_rate(S):
    """Mean win rate, as a count: the (rival, task) pairs the model is strictly ahead of. Divided by T (M - 1) it is the
    mean over tasks of the share of rivals beaten; the count orders models the same way. Higher is better."""
    M, T = S.shape
    wins = np.zeros(M)
    for t in range(T):
        col = S[:, t]
        wins += (col[:, None] > col[None, :]).sum(axis=1)
    return wins


def first_place(scores, g):
    """True if model g is strictly first (no other model ties or beats it)."""
    others = np.delete(scores, g)
    return scores[g] > others.max()


# ---------- minimal investment per rule ----------

def _unit_cost(costs, tasks, T, h, gamma):
    """Objective of a choice in the robustness unit: (cost / h_t)^gamma for each option (cost in points).
    h = None is the points unit."""
    h = np.ones(T) if h is None else np.broadcast_to(np.asarray(h, dtype=float), (T,))
    return np.array([(c / h[t]) ** gamma for c, t in zip(costs, tasks)], dtype=float)

def _waterfill(w, head, h, gap):
    """Quadratic cost sum_t (d_t / h_t)^2 subject to sum_t w_t d_t >= gap and 0 <= d_t <= head_t.
    The optimum is d_t = min(head_t, lam * w_t * h_t^2 / 2), with lam set by the gain constraint
    (bisection). Every task with w_t > 0 and head_t > 0 gets a positive uplift, so the breadth is spread."""
    T = len(w)
    if float((w * head).sum()) < gap:
        return _result(np.zeros(T), False)

    def gain(lam):
        return float((w * np.minimum(head, lam * w * h * h / 2.0)).sum())

    lo, hi = 0.0, 1.0
    while gain(hi) < gap:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if gain(mid) < gap:
            lo = mid
        else:
            hi = mid
    dvec = np.minimum(head, hi * w * h * h / 2.0)
    dvec[w <= 0] = 0.0
    return _result(dvec, gain(hi) >= gap)


def min_cost_mean(S, g, w=None, cap=1.0, h=None, gamma=1, margin=None):
    """Linear rules: A = sum_t w_t s_t. Greedy by leverage w_t per point of uplift.

    Points per unit of A are w_t, so the cheapest way to add a gain Gap in A is to spend on the
    tasks with the largest w_t first, up to the cap; ties in w are broken by headroom, which gives
    the fewest tasks at that cost. Returns (cost, breadth, feasible, uplift).
    Robustness units (R5): h_t is a per-task unit scale, a boost d on task t costs (d / h_t)^gamma. The
    linear case (gamma = 1) is greedy by gain per unit cost, w_t * h_t; gamma = 2 is water-filling.
    h = None is the points unit (h = 1, gamma = 1).
    margin (E6, optional, length m): the target's aggregate must exceed each rival's aggregate by margin_r,
    the confidence margin. None gives the strict first place used in every R5 run.
    """
    T = S.shape[1]
    w = np.full(T, 1.0 / T) if w is None else np.asarray(w, dtype=float) / np.sum(w)
    A = S @ w
    rival = A if margin is None else A + np.asarray(margin, dtype=float)
    gap = np.delete(rival, g).max() - A[g]
    if gap < 0:
        return _result(np.zeros(T), True)
    gap += EPS
    head = np.maximum(np.broadcast_to(cap, (T,)) - S[g], 0.0)
    h = np.ones(T) if h is None else np.broadcast_to(np.asarray(h, dtype=float), (T,))
    if gamma == 2:
        return _waterfill(w, head, h, gap)
    dvec = np.zeros(T)
    # Cost-optimal order is by gain per unit of cost, w_t * h_t; among equal leverage, the largest
    # headroom first, so that the breadth of the cheapest plan is the fewest tasks.
    for t in np.lexsort((-head, -(w * h))):
        if gap <= 0:
            break
        if head[t] <= 0 or w[t] <= 0:
            continue
        need = gap / w[t]  # uplift needed on this task alone
        dvec[t] = min(need, head[t])
        gap -= w[t] * dvec[t]
    return _result(dvec, gap <= 1e-12)


def min_cost_median(S, g, cap=1.0, h=None):
    """Odd T: the target's median exceeds the best rival median M* iff at least (T+1)/2 of its
    scores are strictly above M*. Raise the cheapest of the missing ones to just above M*."""
    M, T = S.shape
    assert T % 2 == 1, "median rule implemented for odd T"
    q = (T + 1) // 2
    med = np.median(S, axis=1)
    Mstar = np.delete(med, g).max()
    if med[g] > Mstar:
        return _result(np.zeros(T), True)
    above = S[g] > Mstar
    need = q - above.sum()
    cap = np.broadcast_to(cap, (T,))
    raise_cost = np.where(above | (Mstar + EPS > cap), np.inf, Mstar + EPS - S[g])
    h = np.ones(T) if h is None else np.broadcast_to(np.asarray(h, dtype=float), (T,))
    # the tasks raised are the cheapest in the unit (raise / h); any increasing cost picks the same set
    chosen = np.argsort(raise_cost / h)[:need]
    dvec = np.zeros(T)
    dvec[chosen] = raise_cost[chosen]
    return _result(dvec, bool(np.isfinite(raise_cost[chosen]).all()))


def min_cost_median_even(S, g, cap=1.0, h=None, gamma=1):
    """Even T, the median is the mean of the two middle scores (np.median). With k = T / 2 and M* the best rival median,
    the target's median exceeds M* iff x_(k) + x_(k+1) > 2 M*. Three cases by the number of the target's final scores
    above M*: at least k + 1 above (both middle scores above; the odd-T count rule with q = k + 1); at most k - 1 above
    (infeasible); exactly k above, the mixed case. In the mixed case let A be the k tasks above and B the rest: one task
    pb of B is raised to beta = 2 M* + EPS - alpha if that is above its score (beta must stay at most M*), and every A
    task is raised to at least alpha > M*. For fixed A and pb the cost is convex in alpha, piecewise linear (gamma 1) or
    piecewise quadratic (gamma 2): its minimum is at a breakpoint or at a stationary point of a segment, all checked.
    Units (R5): a boost d on task t costs (d / h_t)^gamma; h None is the points unit. Returns (cost, breadth, ok, dvec)."""
    M, T = S.shape
    assert T % 2 == 0, "even-T median rule"
    k = T // 2
    cap = np.broadcast_to(cap, (T,))
    h = np.ones(T) if h is None else np.broadcast_to(np.asarray(h, dtype=float), (T,))
    med = np.median(S, axis=1)
    Mstar = np.delete(med, g).max()
    if med[g] > Mstar:
        return _result(np.zeros(T), True)
    s = S[g]
    c = 2 * Mstar + EPS
    best, best_d = np.inf, None
    # count case: at least k + 1 final scores above M*
    above = s > Mstar
    need = k + 1 - above.sum()
    raise_cost = np.where(above | (Mstar + EPS > cap), np.inf, Mstar + EPS - s)
    if need <= 0:
        best, best_d = 0.0, np.zeros(T)
    elif np.isfinite(raise_cost).sum() >= need:
        unit = (raise_cost / h) ** gamma
        chosen = np.argsort(unit)[:need]
        if np.isfinite(unit[chosen]).all():
            d = np.zeros(T)
            d[chosen] = raise_cost[chosen]
            best, best_d = _unit_sum(d, h, gamma), d
    # mixed case: exactly k above; enumerate the above set A (it must contain every task whose score is above M*)
    forced = set(np.nonzero(above)[0])
    for A in itertools.combinations(range(T), k):
        A = set(A)
        if not forced <= A:
            continue
        B = [t for t in range(T) if t not in A]
        hi = min(cap[t] for t in A)  # every A task's final score is at most its ceiling
        for pb in B:
            s_pb = s[pb]
            lo = max(Mstar + EPS, c - cap[pb])  # alpha >= M* + EPS, and beta = c - alpha within pb's ceiling
            if lo > hi:
                continue
            cands = {lo, hi} | {x for x in [c - s_pb] + [s[t] for t in A] if lo <= x <= hi}
            if gamma != 1:
                bps = sorted(cands)
                for a, b in zip(bps, bps[1:]):
                    m = (a + b) / 2
                    act = [t for t in A if s[t] < m]
                    beta_on = m < c - s_pb
                    W = sum(1.0 / h[t] ** 2 for t in act) + (1.0 / h[pb] ** 2 if beta_on else 0.0)
                    if W > 0:
                        R = sum(s[t] / h[t] ** 2 for t in act) + ((c - s_pb) / h[pb] ** 2 if beta_on else 0.0)
                        if a <= R / W <= b:
                            cands.add(R / W)
            for alpha in cands:
                d = np.zeros(T)
                d[pb] = max(s_pb, c - alpha) - s_pb
                for t in A:
                    d[t] = max(0.0, alpha - s[t])
                if np.any(s + d > cap + 1e-12):  # an A task above its ceiling
                    continue
                cost = _unit_sum(d, h, gamma)
                if cost < best:
                    best, best_d = cost, d
    if best_d is None:
        return _result(np.zeros(T), False)
    return _result(best_d, True)


def _unit_sum(d, h, gamma):
    """Cost of an uplift vector in the unit: sum_t (d_t / h_t)^gamma."""
    return float(np.sum((d / h) ** gamma))


def min_cost_maximin(S, g, cap=1.0):
    """The target's minimum over tasks must exceed the best rival minimum theta."""
    T = S.shape[1]
    theta = np.delete(S.min(axis=1), g).max()
    cap = np.broadcast_to(cap, (T,))
    below = S[g] < theta + EPS  # every task must end above theta
    if (cap[below] < theta + EPS).any():
        return _result(np.zeros(T), False)
    dvec = np.where(below, theta + EPS - S[g], 0.0)
    return _result(dvec, True)


def min_cost_mean_rank(S, g, cap=1.0, h=None, gamma=1):
    """Mean competition rank. Exact MILP over, per task, the level the target is lifted to.

    Level choices per task t: no change, or lift to just above a rival value v >= s_gt (cost v + EPS - s_gt;
    v = s_gt passes the rivals tied with the target for EPS), or, where the ceiling allows reaching v but not
    above it, a tie at v > s_gt (cost v - s_gt; the rivals on v are not passed). For a level, the target's rank
    in t is 1 + #{r: s_rt > v}; rival r's rank in t rises by one iff the target passes it. Rank sums are integers,
    so 'strictly lower mean rank' is R_g' + 1 <= R_r'.
    """
    M, T = S.shape
    cap_t = np.broadcast_to(cap, (T,))
    R = competition_ranks(S)
    Rsum = R.sum(axis=1)
    rivals = [r for r in range(M) if r != g]
    # Enumerate levels per task.
    var_task, var_cost, var_rank_g = [], [], []
    inc_rows = []  # per variable: dict rival -> increment
    for t in range(T):
        col = S[:, t]
        base_above = col[g] > col  # rivals below target now
        # no-change level
        options = [(col[g], None)]
        for v in sorted(set(col[np.arange(M) != g][col[np.arange(M) != g] >= col[g]])):
            if v + EPS <= cap_t[t]:
                options.append((v, "lift"))  # v = col[g] passes the rivals tied with the target, for EPS
            elif col[g] < v <= cap_t[t]:
                options.append((v, "tie"))
        for v, kind in options:
            if kind is None:
                cost = 0.0
                new_above = col < col[g]  # target stays at its score
                rank_g = 1 + (col[np.arange(M) != g] > col[g]).sum()
            else:
                cost = (v + EPS if kind == "lift" else v) - col[g]
                # target at v+eps passes every rival with score <= v; at v it passes only those below v
                new_above = col <= v if kind == "lift" else col < v
                rank_g = 1 + (col[np.arange(M) != g] > v).sum()
            inc = new_above.astype(int) - base_above.astype(int)
            var_task.append(t)
            var_cost.append(cost)
            var_rank_g.append(rank_g)
            inc_rows.append(inc)
    nvar = len(var_cost)
    # constraints
    A_eq = lil_matrix((T, nvar))
    for i, t in enumerate(var_task):
        A_eq[t, i] = 1.0
    A_ub = lil_matrix((len(rivals), nvar))
    b_ub = np.zeros(len(rivals))
    inc_arr = np.array(inc_rows)  # nvar x M
    rank_g_arr = np.array(var_rank_g, dtype=float)
    for k, r in enumerate(rivals):
        # sum_x x (rank_g - inc_r) <= R_r - 1
        coef = rank_g_arr - inc_arr[:, r]
        for i in np.nonzero(coef)[0]:
            A_ub[k, i] = coef[i]
        b_ub[k] = Rsum[r] - 1
    # Rank sums are constant except through choices, so the rivals' constraint is the only inequality.
    c = _unit_cost(var_cost, var_task, T, h, gamma)
    res = milp(c=c,
               constraints=[LinearConstraint(A_eq.tocsr(), 1.0, 1.0),
                            LinearConstraint(A_ub.tocsr(), -np.inf, b_ub)],
               integrality=np.ones(nvar), bounds=Bounds(0, 1), options=MILP_OPTIONS)
    if res.status != 0:
        return _result(np.zeros(T), False)
    x = np.round(res.x).astype(bool)
    dvec = np.zeros(T)
    for i in np.nonzero(x)[0]:
        dvec[var_task[i]] = var_cost[i]
    return _result(dvec, True)


def min_cost_plurality(S, g, cap=1.0, h=None, gamma=1):
    """Plurality of task wins: the target must win strictly more tasks than every rival.

    A model wins a task if it has the best score there (ties share the win). Lifting the target strictly
    above the best rival v_j on task j makes it the sole winner there and removes the win from every rival
    holding v_j. Per task j with the target at or below v_j there is one binary choice x_j (cost
    v_j + EPS - s_gj, only if the ceiling allows it; where the ceiling allows v_j but not above it, a tie at v_j,
    cost v_j - s_gj, shares the win and removes none from the holders); a task the target already wins is fixed. With
    k = target wins and c_r = rival r's wins on the board, first place needs k >= c_r' + 1 for every
    rival, which is one linear constraint per rival. Solved exactly as a 0/1 integer program.
    Returns (cost, breadth, feasible, uplift).
    """
    M, T = S.shape
    cap_t = np.broadcast_to(cap, (T,))
    rivals = [r for r in range(M) if r != g]
    c_wins = score_plurality(S)  # board wins, target included
    K0 = 0.0  # target's wins that no choice changes
    dec_cols, dec_cost, dec_alpha, dec_holders = [], [], [], []
    for t in range(T):
        col = S[:, t]
        v = col[rivals].max()
        if col[g] > v:
            K0 += 1  # already the sole winner
            continue
        tie = float(col[g] == v)
        K0 += tie  # a tie already counts as a win for the target
        if v > cap_t[t]:
            continue  # ceiling does not reach the best rival on this task
        if v + EPS > cap_t[t]:
            # at the ceiling only a tie with v is reachable: the target shares the win and the holders keep theirs
            if not tie:
                dec_cols.append(t)
                dec_cost.append(v - col[g])
                dec_alpha.append(1.0)
                dec_holders.append(np.zeros(M, dtype=bool))
            continue
        dec_cols.append(t)
        dec_cost.append(v + EPS - col[g])
        dec_alpha.append(1.0 - tie)
        dec_holders.append(np.array([col[r] == v for r in range(M)]))
    nd = len(dec_cols)
    b_lo = np.array([c_wins[r] - K0 + 1 for r in rivals])
    if nd == 0:
        feasible = bool((b_lo <= 0).all())
        return _result(np.zeros(T), feasible)
    A = np.zeros((len(rivals), nd))
    for k, r in enumerate(rivals):
        for i in range(nd):
            A[k, i] = dec_alpha[i] + float(dec_holders[i][r])
    c = _unit_cost(dec_cost, dec_cols, T, h, gamma)
    res = milp(c=c, constraints=[LinearConstraint(A, b_lo, np.inf)],
               integrality=np.ones(nd), bounds=Bounds(0, 1), options=MILP_OPTIONS)
    if res.status != 0:
        return _result(np.zeros(T), False)
    dvec = np.zeros(T)
    for i in np.nonzero(np.round(res.x).astype(bool))[0]:
        dvec[dec_cols[i]] = dec_cost[i]
    return _result(dvec, True)


def min_cost_win_rate(S, g, cap=1.0, h=None, gamma=1):
    """Mean win rate: the target's count of (rival, task) pairs it is strictly ahead of must exceed every rival's count.

    Per task the target is lifted to a level, chosen as in min_cost_mean_rank: no change, a lift to just above a rival
    value v (cost v + EPS - s_gt; the target then beats the rivals at or below v), or a tie at v (cost v - s_gt; it beats
    only the rivals strictly below v). At a level v the target's count rises by the rivals it passes, and each rival loses
    one win for every task on which the target passes it (its count changes only through its comparison with the target).
    First place is one linear constraint per rival: (target count - rival count) >= 1 after the choices. Exact 0/1 MILP.
    Returns (cost, breadth, feasible, uplift).
    """
    M, T = S.shape
    cap_t = np.broadcast_to(cap, (T,))
    rivals = [r for r in range(M) if r != g]
    W = score_win_rate(S)
    var_task, var_cost, var_gain, var_dhit = [], [], [], []
    for t in range(T):
        col = S[:, t]
        c = col[g]
        base_hit = col > c  # rivals strictly ahead of the target now
        base_gain = int((col[rivals] < c).sum())
        options = [(c, None)]
        for v in sorted(set(col[rivals][col[rivals] >= c])):
            if v + EPS <= cap_t[t]:
                options.append((v, "lift"))
            elif c < v <= cap_t[t]:
                options.append((v, "tie"))
        for v, kind in options:
            if kind is None:
                cost, level, gain = 0.0, c, base_gain
            elif kind == "lift":
                cost, level, gain = v + EPS - c, v, int((col[rivals] <= v).sum())
            else:
                cost, level, gain = v - c, v, int((col[rivals] < v).sum())
            var_task.append(t)
            var_cost.append(cost)
            var_gain.append(gain - base_gain)
            var_dhit.append((col > level).astype(int) - base_hit.astype(int))
    nvar = len(var_cost)
    A_eq = lil_matrix((T, nvar))
    for i, t in enumerate(var_task):
        A_eq[t, i] = 1.0
    gain_arr = np.array(var_gain, dtype=float)
    dhit_arr = np.array(var_dhit, dtype=float)  # nvar x M
    A_ub = lil_matrix((len(rivals), nvar))
    b_ub = np.zeros(len(rivals))
    for k, r in enumerate(rivals):
        # target's count change minus rival r's count change >= 1 + W_r - W_g
        coef = gain_arr - dhit_arr[:, r]
        for i in np.nonzero(coef)[0]:
            A_ub[k, i] = -coef[i]
        b_ub[k] = W[g] - W[r] - 1
    c = _unit_cost(var_cost, var_task, T, h, gamma)
    res = milp(c=c,
               constraints=[LinearConstraint(A_eq.tocsr(), 1.0, 1.0),
                            LinearConstraint(A_ub.tocsr(), -np.inf, b_ub)],
               integrality=np.ones(nvar), bounds=Bounds(0, 1), options=MILP_OPTIONS)
    if res.status != 0:
        return _result(np.zeros(T), False)
    dvec = np.zeros(T)
    for i in np.nonzero(np.round(res.x).astype(bool))[0]:
        dvec[var_task[i]] = var_cost[i]
    return _result(dvec, True)


def _beat_matrix(S):
    """Pairwise majority: beat[a, b] is True if model a is strictly ahead of b on more than half the tasks."""
    M, T = S.shape
    win = np.zeros((M, M), dtype=np.int32)
    for t in range(T):
        col = S[:, t]
        win += col[:, None] > col[None, :]
    beat = win >= T // 2 + 1
    np.fill_diagonal(beat, False)
    return beat


def score_copeland(S):
    """Copeland count: the number of rivals the model beats by a strict majority of tasks (a tie on tasks is no win).
    Higher is better."""
    return _beat_matrix(S).sum(axis=1).astype(float)


def min_cost_copeland(S, g, cap=1.0, h=None, gamma=1):
    """Copeland: the target must beat more rivals by a strict task majority than any rival does.

    Per task the target takes one level, as in min_cost_win_rate. Its wins over rival r are the tasks with a level above
    s_rt, and r's wins over the target the tasks with s_rt above the level. Indicator zW_r = 1 requires the target's wins
    over r to be at least q = T // 2 + 1; zL_r = 1 whenever r's wins over the target reach q. The target's count is
    C = sum_r zW_r, and rival r's count is K_r + zL_r, where K_r counts r's wins over the other rivals (fixed). First place
    is C - zL_r >= K_r + 1 for every rival. Exact 0/1 MILP with one integer count.
    Returns (cost, breadth, feasible, uplift).
    """
    M, T = S.shape
    q = T // 2 + 1
    cap_t = np.broadcast_to(cap, (T,))
    rivals = [r for r in range(M) if r != g]
    nR = len(rivals)
    beat = _beat_matrix(S)
    K = beat[rivals].sum(axis=1) - beat[rivals, g]  # each rival's count over the other rivals
    var_task, var_cost, tw_rows, rw_rows = [], [], [], []
    for t in range(T):
        col = S[:, t]
        c = col[g]
        others = col[rivals]
        levels = [c]
        for v in sorted(set(others[others >= c])):
            if v + EPS <= cap_t[t]:
                levels.append(v + EPS)
            elif c < v <= cap_t[t]:
                levels.append(v)
        for lv in levels:
            var_task.append(t)
            var_cost.append(lv - c)
            tw_rows.append(lv > others)
            rw_rows.append(others > lv)
    nx = len(var_cost)
    var_task = np.array(var_task)
    tw = np.array(tw_rows)  # nx x nR, booleans: the target is ahead of rival j on the task at this level
    rw = np.array(rw_rows)  # rival j is ahead of the target
    # columns: x (nx), zW (nR), zL (nR), C (1); rows: one level per task, wins, rival wins, C = sum zW, first place
    iW, iL, iC = nx, nx + nR, nx + 2 * nR
    ncol = nx + 2 * nR + 1
    jR = np.arange(nR)
    rA, rB, rC = T, T + nR, T + 2 * nR
    rD = T + 2 * nR + 1
    nrow = rD + nR
    ii, jj = np.nonzero(tw)
    ki, kj = np.nonzero(rw)
    rows = np.concatenate([var_task, rA + jj, np.full(nR, rA) + jR * 0 + jR, rB + kj, rB + jR,
                           np.full(nR, rC), np.full(1, rC), rD + jR, rD + jR])
    cols = np.concatenate([np.arange(nx), ii, iW + jR, ki, iL + jR,
                           iW + jR, np.array([iC]), np.full(nR, iC), iL + jR])
    vals = np.concatenate([np.ones(nx), np.ones(len(ii)), np.full(nR, -float(q)), np.ones(len(ki)),
                           np.full(nR, -float(T - q + 1)), np.ones(nR), np.array([-1.0]), np.ones(nR),
                           -np.ones(nR)])
    lo = np.concatenate([np.ones(T), np.zeros(nR), np.full(nR, -np.inf), np.zeros(1), (K + 1).astype(float)])
    hi = np.concatenate([np.ones(T), np.full(nR, np.inf), np.full(nR, float(q - 1)), np.zeros(1), np.full(nR, np.inf)])
    from scipy.sparse import coo_matrix
    A = coo_matrix((vals, (rows, cols)), shape=(nrow, ncol)).tocsr()
    c = np.zeros(ncol)
    c[:nx] = _unit_cost(var_cost, var_task, T, h, gamma)
    ub = np.ones(ncol)
    ub[iC] = nR
    res = milp(c=c, constraints=[LinearConstraint(A, lo, hi)],
               integrality=np.ones(ncol), bounds=Bounds(0, ub), options=MILP_OPTIONS)
    if res.status != 0:
        return _result(np.zeros(T), False)
    dvec = np.zeros(T)
    for i in np.nonzero(np.round(res.x[:nx]).astype(bool))[0]:
        dvec[var_task[i]] = var_cost[i]
    return _result(dvec, True)


RULES = {
    "mean": lambda S, g, cap: min_cost_mean(S, g, None, cap),
    "micro": None,  # bound at call time, needs n_eval weights
    "median": lambda S, g, cap: min_cost_median(S, g, cap),
    "maximin": lambda S, g, cap: min_cost_maximin(S, g, cap),
    "mean_rank": lambda S, g, cap: min_cost_mean_rank(S, g, cap),
    "win_rate": lambda S, g, cap: min_cost_win_rate(S, g, cap),
    "median_even": lambda S, g, cap: min_cost_median_even(S, g, cap),
    "copeland": lambda S, g, cap: min_cost_copeland(S, g, cap),
}

SCORE = {
    "mean": score_mean,
    "median": score_median,
    "maximin": score_maximin,
    "mean_rank": score_mean_rank,
    "plurality": score_plurality,
    "win_rate": score_win_rate,
    "median_even": score_median,
    "copeland": score_copeland,
}


def verify(S, g, dvec, rule, cap=1.0, w=None):
    """Independent check: apply the uplift, re-score with the rule, and test first place
    (strict). Returns (ok, achieved_margin). Used on every reported solution."""
    S2 = S.copy()
    S2[g] = np.minimum(cap, S[g] + dvec)
    if rule == "micro":
        scores = score_mean(S2, w)
    else:
        scores = SCORE[rule](S2)
    return first_place(scores, g), float(scores[g] - np.delete(scores, g).max())
