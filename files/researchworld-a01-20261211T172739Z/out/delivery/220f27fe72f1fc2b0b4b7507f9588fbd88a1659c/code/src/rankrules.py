"""Rival-dependent rules, solved exactly against ALL rivals (no contender restriction as an assumption).

Closure convention (infimum of 'strictly first'): p passes a rival r on task t when its new score >= r's score in the continuum
(infimum mode, eps=0) or when it exceeds it by one grid unit eps_t (grid mode).  Ties with p's own initial score are passed for free in
infimum mode (limit of an arbitrarily small gain); in grid mode a tie costs eps_t.  Borda credit: 1 per rival beaten, 1/2 per tie
(only relevant at the initial state in grid mode); mean rank and mean win rate induce the same order (see docs).
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

INF = np.inf

def borda_scores(S):
    """Borda count with ties = 1/2: sum over tasks of #beaten (+0.5 per tie)."""
    n, m = S.shape; B = np.zeros(n)
    for t in range(m):
        s = np.sort(S[:, t]); lo = np.searchsorted(s, S[:, t], 'left'); hi = np.searchsorted(s, S[:, t], 'right')
        B += lo + 0.5 * (hi - lo - 1)
    return B

def borda_first_cost0(S, p):
    B = borda_scores(S); return B[p] >= np.delete(B, p).max() + 1e-12 and (B[p] > np.delete(B, p).max())

def _ladders(S, p, eps, U):
    """per task: rungs sorted by the delta that unlocks them: (need[], members[], weight[]).  Infimum mode (eps=0): one rung per distinct
    rival score above p, weight 1.  Grid mode (eps>0): rival score v is reached by a tie rung (level v-s_p, credit 1/2) and a pass rung
    (level v-s_p+eps, another 1/2); an initial tie has only the pass rung."""
    n, m = S.shape; out = []
    for t in range(m):
        col = S[:, t]; grid = eps[t] > 0
        above = np.where(((col >= col[p]) if grid else (col > col[p])) & (np.arange(n) != p))[0]
        if len(above) == 0: out.append((np.array([]), [], np.array([]))); continue
        o = above[np.argsort(col[above], kind='stable')]
        v = col[o]; vals, start = np.unique(v, return_index=True)
        groups = np.split(o, start[1:])
        rungs = []                                   # (level, order, members, weight)
        for val, g in zip(vals, groups):
            if not grid: rungs.append((val - col[p], 0, g, 1.0)); continue
            if val > col[p]: rungs.append((val - col[p], 0, g, 0.5))
            rungs.append((val - col[p] + eps[t], 1, g, 0.5))
        rungs.sort(key=lambda r: (r[0], r[1]))
        keep = [r for r in rungs if r[0] <= U[t] - col[p] + 1e-12]
        out.append((np.array([r[0] for r in keep]), [r[2] for r in keep], np.array([r[3] for r in keep])))
    return out

def solve_borda(S, p, w, cap=None, eps=None, U=None, time_limit=60, mip_gap=1e-9):
    """Exact min cost (sum w_t delta_t) to make p strictly first under Borda/mean rank/mean win rate.  Returns (cost, delta, info)."""
    n, m = S.shape; U = np.ones(m) * np.inf if U is None else U
    eps = np.zeros(m) if eps is None else eps
    cap = (U - S[p]) if cap is None else np.minimum(cap, U - S[p])
    Uc = S[p] + cap
    # closure state at delta = 0
    idx = np.arange(n); rest = idx != p
    Bc_p = 0.0; Bc_r = np.zeros(n)
    if np.all(eps == 0):                     # infimum mode: ties with p go to p
        Bc_p = sum(((S[rest, t] <= S[p, t]).sum()) for t in range(m))
    else:                                    # grid mode: ties stay ties
        Bc_p = sum(((S[rest, t] < S[p, t]).sum() + 0.5 * (S[rest, t] == S[p, t]).sum()) for t in range(m))
    Sr = S[rest]; Br_wo = borda_scores(Sr)           # Borda of rivals excluding p
    ridx = idx[rest]
    Bc_r_rest = Br_wo.copy()
    for t in range(m):
        if np.all(eps == 0): Bc_r_rest += (Sr[:, t] > S[p, t])
        else: Bc_r_rest += (Sr[:, t] > S[p, t]) + 0.5 * (Sr[:, t] == S[p, t])
    R = 0.5 + Bc_r_rest - Bc_p              # need A + k_r >= R_r
    if R.max() <= 0: return 0.0, np.zeros(m), dict(status='already')
    lad = _ladders(S, p, eps * 1.0, Uc)
    # variables: y_{t,g} ; A (continuous)
    cols = []; offs = [0]
    for t in range(m):
        cols.append(len(lad[t][1])); offs.append(offs[-1] + len(lad[t][1]))
    ny = offs[-1]
    if ny == 0: return INF, np.full(m, np.nan), dict(status='infeasible')
    nv = ny + 1
    c = np.zeros(nv); cnt = np.zeros(ny)
    rows = []; cs = []; vs = []; lb = []; ub = []; r_i = 0
    def add(entries, l, u):
        nonlocal r_i
        for cc, vv in entries: rows.append(r_i); cs.append(cc); vs.append(vv)
        lb.append(l); ub.append(u); r_i += 1
    # cost: delta_t = sum_g step_g y_{t,g}, step = need_g - need_{g-1}
    for t in range(m):
        need = lad[t][0]; prev = 0.0
        for g in range(cols[t]):
            c[offs[t] + g] = w[t] * (need[g] - prev); prev = need[g]
            cnt[offs[t] + g] = len(lad[t][1][g]) * lad[t][2][g]
            if g > 0: add([(offs[t] + g, 1.0), (offs[t] + g - 1, -1.0)], -np.inf, 0.0)   # y_g <= y_{g-1}
    add([(i, cnt[i]) for i in range(ny)] + [(ny, -1.0)], 0.0, 0.0)                      # A = sum cnt*y
    # rival constraints (only those that can bind: R_r > R_max - m)
    Rmax = R.max(); cand = np.where(R > Rmax - m - 1e-9)[0]
    pos = {}   # (t, rival)->(offs+g)
    for t in range(m):
        for g, mem in enumerate(lad[t][1]):
            for r in mem: pos.setdefault((t, r), []).append((offs[t] + g, lad[t][2][g]))
    for r_local in cand:
        r = ridx[r_local]
        add([(ny, 1.0)] + [e for t in range(m) if (t, r) in pos for e in pos[(t, r)]], R[r_local], np.inf)
    A = coo_matrix((vs, (rows, cs)), shape=(r_i, nv)).tocsr()
    integ = np.concatenate([np.ones(ny), [0]])
    bounds = Bounds(np.zeros(nv), np.concatenate([np.ones(ny), [np.inf]]))
    res = milp(c, constraints=LinearConstraint(A, lb, ub), integrality=integ, bounds=bounds,
               options=dict(time_limit=time_limit, mip_rel_gap=mip_gap))
    if res.x is None: return INF, np.full(m, np.nan), dict(status='infeasible' if res.status == 2 else 'fail%d' % res.status)
    y = res.x[:ny]; d = np.zeros(m)
    for t in range(m):
        need = lad[t][0]; yy = np.round(y[offs[t]:offs[t + 1]])
        if yy.sum() > 0: d[t] = need[int(yy.sum()) - 1]
    return float((w * d).sum()), d, dict(status='optimal' if res.status == 0 else 'timelimit', gap=getattr(res, 'mip_gap', None), nvars=nv, ncons=r_i)


def wincount_scores(S):
    """win-count: number of tasks on which the model attains the task maximum (shared wins counted for each holder)."""
    mx = S.max(0, keepdims=True)
    return (S >= mx).sum(1).astype(float)

def solve_wincount(S, p, w, cap=None, U=None, time_limit=30):
    """Exact min cost to make p strictly first on win-count (infimum/closure semantics: reaching a rival's best score on a task, plus an
    arbitrarily small amount, wins the task; initial ties are passed for free).  Binary x_t = 'p takes task t'."""
    n, m = S.shape; U = np.full(m, np.inf) if U is None else U
    cap = (U - S[p]) if cap is None else np.minimum(cap, U - S[p])
    rest = np.arange(n) != p; Sr = S[rest]; M = Sr.max(0)
    p_ok = S[p] >= M                                           # p already wins (strictly, or by a free tie)
    P0 = float(p_ok.sum())
    hold = (Sr >= M[None, :]) & ~p_ok[None, :]                 # rival r holds task t's maximum that p does not yet own
    Wr = hold.sum(1).astype(float)
    lvl = np.where(p_ok, 0.0, M - S[p]); avail = (lvl <= cap + 1e-12) & ~p_ok
    # sum_t x_t (1 + hold_rt) >= 1 + Wr - P0  for every rival
    need = 1.0 + Wr - P0
    rows = np.where(need > 0)[0]
    if len(rows) == 0: return 0.0, np.zeros(m), dict(status='already')
    A = (1.0 + hold[rows]) * avail[None, :]
    res = milp(w * lvl, constraints=LinearConstraint(A, need[rows], np.inf), integrality=np.ones(m),
               bounds=Bounds(np.zeros(m), avail.astype(float)), options=dict(time_limit=time_limit))
    if res.x is None: return INF, np.full(m, np.nan), dict(status='infeasible')
    d = np.round(res.x) * lvl
    return float((w * d).sum()), d, dict(status='optimal' if res.status == 0 else 'timelimit')


def copeland_scores(S):
    """Copeland score: number of rivals beaten in the pairwise task-majority comparison (a tie of task counts = 1/2)."""
    n, m = S.shape; C = np.zeros(n)
    for a in range(n):
        wa = (S[a][None, :] > S).sum(1); wb = (S[a][None, :] < S).sum(1)
        o = np.where(wa > wb, 1.0, np.where(wa == wb, 0.5, 0.0)); o[a] = 0.0; C[a] = o.sum()
    return C

def solve_copeland(S, p, w, cap=None, U=None, time_limit=120, mip_gap=1e-9):
    """Exact min cost to make p strictly first on Copeland (infimum semantics as in solve_borda).  Variables: ladder y_{t,g} (as Borda),
    a_r (p beats-or-ties r), b_r (p beats r); o_r=(a_r+b_r)/2 for even m, o_r=b_r for odd m."""
    n, m = S.shape; U = np.full(m, np.inf) if U is None else U
    cap = (U - S[p]) if cap is None else np.minimum(cap, U - S[p]); Uc = S[p] + cap
    idx = np.arange(n); rest = idx != p; ridx = idx[rest]; Sr = S[rest]
    # rivals' Copeland among rivals only
    Cr = copeland_scores(Sr)
    base = (S[p][None, :] >= Sr).sum(1).astype(float)            # tasks where p already >= r (ties free)
    lad = _ladders(S, p, np.zeros(m), Uc)
    kB = m // 2 + 1; kA = (m + 1) // 2                           # counts needed to beat / to at least tie
    even = (m % 2 == 0); kA = m // 2 if even else (m + 1) // 2
    # variables: y rungs | a_r | b_r | Cp
    offs = [0]
    for t in range(m): offs.append(offs[-1] + len(lad[t][1]))
    ny = offs[-1]; nr = n - 1
    ia = ny; ib = ny + nr; icp = ny + 2 * nr; nv = icp + 1
    c = np.zeros(nv); rows = []; cs = []; vs = []; lb = []; ub = []; ri = [0]
    def add(entries, l, u):
        for cc, vv in entries: rows.append(ri[0]); cs.append(cc); vs.append(vv)
        lb.append(l); ub.append(u); ri[0] += 1
    pos = {}
    for t in range(m):
        need = lad[t][0]; prev = 0.0
        for g in range(len(need)):
            c[offs[t] + g] = w[t] * (need[g] - prev); prev = need[g]
            if g > 0: add([(offs[t] + g, 1.0), (offs[t] + g - 1, -1.0)], -np.inf, 0.0)
            for r in lad[t][1][g]: pos.setdefault(r, []).append(offs[t] + g)     # r is a global index here
    loc = {int(r): i for i, r in enumerate(ridx)}
    for r_g, i in loc.items():
        cnt = [(col, 1.0) for col in pos.get(r_g, [])]
        if even:
            add(cnt + [(ia + i, -float(kA))], -base[i], np.inf)   # base + sum y >= kA a
        else:
            pass
        add(cnt + [(ib + i, -float(kB))], -base[i], np.inf)                                                # base + sum y >= kB b
        if even: add([(ib + i, 1.0), (ia + i, -1.0)], -np.inf, 0.0)                                       # b <= a
    # Cp = sum o_r
    ent = [(icp, -1.0)]
    for i in range(nr): ent += ([(ia + i, 0.5), (ib + i, 0.5)] if even else [(ib + i, 1.0)])
    add(ent, 0.0, 0.0)
    cmax = Cr.max(); cand = np.where(Cr > cmax - 1.0 - 1e-9)[0]
    # Cp + o_r >= Cr + 1.5
    for i in cand:
        e = [(icp, 1.0)] + ([(ia + i, 0.5), (ib + i, 0.5)] if even else [(ib + i, 1.0)])
        add(e, Cr[i] + 1.5, np.inf)
    A = coo_matrix((vs, (rows, cs)), shape=(ri[0], nv)).tocsr()
    integ = np.concatenate([np.ones(ny), np.ones(2 * nr), [0]])
    ubv = np.concatenate([np.ones(ny), np.ones(2 * nr) if even else np.concatenate([np.zeros(nr), np.ones(nr)]), [np.inf]])
    # quick feasibility short-circuit: p already first?
    Cp0 = ((base * 2 > m) + 0.5 * (base * 2 == m)).sum()
    res = milp(c, constraints=LinearConstraint(A, lb, ub), integrality=integ, bounds=Bounds(np.zeros(nv), ubv),
               options=dict(time_limit=time_limit, mip_rel_gap=mip_gap))
    if res.x is None: return INF, np.full(m, np.nan), dict(status='infeasible' if res.status == 2 else 'fail%d' % res.status)
    y = np.round(res.x[:ny]); d = np.zeros(m)
    for t in range(m):
        k = int(y[offs[t]:offs[t + 1]].sum())
        if k > 0: d[t] = lad[t][0][k - 1]
    return float((w * d).sum()), d, dict(status='optimal' if res.status == 0 else 'timelimit')
