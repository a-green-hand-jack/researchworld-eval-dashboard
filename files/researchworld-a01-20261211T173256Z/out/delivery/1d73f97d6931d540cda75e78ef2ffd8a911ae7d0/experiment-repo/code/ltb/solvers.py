"""Exact price-of-first-place solvers.

Instance: model t with scores s (m,), rivals R ((N-1) x m) held fixed, per-task reach e (m,) >= s (the highest score t can be
boosted to: min(s + B, ceiling)).  A plan is delta >= 0 with s + delta <= e.  Price coordinates:
  breadth k  = number of tasks with delta_j > 0,  depth = sum_j c_j delta_j (c_j = 1: score points).
Every solver returns None if no plan makes t strictly first (margin EPS), else a dict(k, depth, delta).
Exact methods: closed form (equal-weight linear rules, quantile rules incl. median/min), HiGHS MILP (weighted linear rules with
cardinality, Borda / mean win rate, plurality, Copeland).  Plans are re-verified by recomputing the ranking in tests/experiments.
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix, lil_matrix, vstack, hstack, identity
from .rules import EPS, median_rank, agg_quantile, win_credits, task_winners

INF = float("inf")
TIME_LIMIT = 60.0
# audit of every HiGHS call in this process: n, optimal (status 0), infeasible (proven, status 2), limit_sol / limit_nosol (time limit with / without
# an incumbent), other (any other status), maxgap (largest reported relative MIP gap).  A time limit without an incumbent would be read as "infeasible".
STATS = dict(n=0, optimal=0, infeasible=0, limit_sol=0, limit_nosol=0, other=0, maxgap=0.0, wgap=0.0)


def stats_snapshot():
    STATS["wgap"] = 0.0                      # window maximum of the MIP gap, restarted at each snapshot
    return dict(STATS)


def stats_delta(a, b=None):
    b = STATS if b is None else b
    d = {k: b[k] - a[k] for k in a if k not in ("maxgap", "wgap")}; d["maxgap"] = b["wgap"]; return d


class Inst:
    def __init__(self, S, t, reach):
        self.S = S; self.t = t; self.N, self.m = S.shape
        self.s = S[t].copy(); self.R = np.delete(S, t, axis=0)
        self.reach = np.maximum(np.asarray(reach, float), self.s)
        self.u = self.reach - self.s


def _plan(inst, delta, c=None):
    delta = np.asarray(delta, float); delta = np.where(delta > 1e-12, delta, 0.0)
    c = np.ones(inst.m) if c is None else c
    return dict(k=int((delta > 0).sum()), depth=float((c * delta).sum()), delta=delta)


def _milp(c, rows, lbs, ubs, integrality, lb, ub, time_limit=TIME_LIMIT):
    A = vstack(rows).tocsr() if len(rows) else csr_matrix((0, len(c)))
    cons = [LinearConstraint(A, lbs, ubs)] if len(rows) else []
    res = milp(c, constraints=cons, integrality=integrality, bounds=Bounds(lb, ub),
               options=dict(time_limit=time_limit, mip_rel_gap=1e-9, presolve=True))
    STATS["n"] += 1
    if res.status == 0: STATS["optimal"] += 1
    elif res.status == 2: STATS["infeasible"] += 1
    elif res.status == 1: STATS["limit_sol" if res.x is not None else "limit_nosol"] += 1
    else: STATS["other"] += 1
    g = float(getattr(res, "mip_gap", 0.0) or 0.0); STATS["maxgap"] = max(STATS["maxgap"], g); STATS["wgap"] = max(STATS["wgap"], g)
    return res


# ------------------------------------------------------------------ linear (mean family)
def lin_gap(inst, a):
    """Aggregate gap t must close: max_r a.R_r - a.s (+margin)."""
    return float((inst.R @ a).max() - inst.s @ a) + EPS


def solve_lin(inst, a, c=None, k=None, G=None):
    """min sum c_j d_j  s.t. sum a_j d_j >= G, 0<=d<=u, at most k nonzero (k None: unrestricted). a_j>0."""
    m = inst.m; a = np.asarray(a, float); c = np.ones(m) if c is None else np.asarray(c, float)
    G = lin_gap(inst, a) if G is None else G
    if G <= 0:
        return _plan(inst, np.zeros(m), c)
    cap = a * inst.u
    kk = m if k is None else min(k, m)
    if np.sort(cap)[::-1][:kk].sum() < G - 1e-12:
        return None
    ratio = a / c
    if np.allclose(ratio, ratio[0]):             # all tasks equally cheap per aggregate unit: depth fixed, any cover works
        d = np.zeros(m); need = G
        for j in np.argsort(-cap):               # fewest tasks first
            take = min(cap[j], need); d[j] = take / a[j]; need -= take
            if need <= 1e-15: break
        return _plan(inst, d, c)
    if k is None or k >= m:                      # fractional knapsack, cheapest aggregate per unit cost first
        d = np.zeros(m); need = G
        for j in np.argsort(-ratio):
            take = min(cap[j], need); d[j] = take / a[j]; need -= take
            if need <= 1e-15: break
        return _plan(inst, d, c)
    # cardinality-constrained: MILP over (d_j, z_j)
    I = identity(m, format="csr"); Z = csr_matrix((m, m))
    rows = [hstack([csr_matrix(-a[None, :]), csr_matrix((1, m))]),                 # -a.d <= -G
            hstack([I, -csr_matrix(np.diag(inst.u))]),                              # d_j - u_j z_j <= 0
            hstack([csr_matrix((1, m)), csr_matrix(np.ones((1, m)))])]              # sum z <= k
    ubs = np.concatenate([[-G], np.zeros(m), [k]]); lbs = -np.inf * np.ones(len(ubs))
    res = _milp(np.concatenate([c, np.zeros(m)]), rows, lbs, ubs, np.concatenate([np.zeros(m), np.ones(m)]),
                np.zeros(2 * m), np.concatenate([inst.u, np.ones(m)]))
    if res.x is None: return None
    return _plan(inst, res.x[:m], c)


def min_breadth_lin(inst, a, c=None):
    G = lin_gap(inst, a)
    if G <= 0: return 0
    cap = np.sort(a * inst.u)[::-1]; cs = np.cumsum(cap)
    idx = np.nonzero(cs >= G - 1e-12)[0]
    return None if len(idx) == 0 else int(idx[0]) + 1


# ------------------------------------------------------------------ units (tasks, or bundles of tasks boosted by one common delta)
def _units(inst, groups):
    return [np.array([j]) for j in range(inst.m)] if groups is None else [np.asarray(g) for g in groups]


def _unit_cost(inst, g, delta):
    """Total task-points added when every task of the unit is raised by delta (each clipped at its reach)."""
    return float(np.minimum(delta, inst.u[g]).sum())


def _thr(inst, g):
    """Per rival x task-of-unit: boost at which t passes the rival on that task (inf if out of reach)."""
    th = inst.R[:, g] - inst.s[g][None, :] + EPS
    th = np.where(th < EPS, EPS, th)                       # rival at or below t (tie or below): pass costs EPS
    return np.where(th <= inst.u[g][None, :] + 1e-12, th, np.inf)


# ------------------------------------------------------------------ quantile rules (r-th largest; median, min, max)
def solve_quantile(inst, r, groups=None):
    """Need >= r tasks with score >= v+EPS, v = best rival's r-th largest score. Minimal-breadth, minimal-depth plan.
    Singleton units: closed form.  Bundles: MILP over one boost level per bundle."""
    v = agg_quantile(inst.R, r).max() + EPS
    have = int((inst.s >= v).sum())
    if have >= r:
        return _plan(inst, np.zeros(inst.m))
    if groups is None:
        need = r - have
        short = np.where((inst.s < v) & (inst.reach >= v - 1e-12), v - inst.s, np.inf)
        order = np.argsort(short)[:need]
        if not np.isfinite(short[order]).all():
            return None
        d = np.zeros(inst.m); d[order] = short[order]
        return _plan(inst, d)
    units = _units(inst, groups)
    cols, cost, cnt, uid = [], [], [], []
    base = 0
    for ui, g in enumerate(units):
        sg = inst.s[g]; ok = sg >= v
        base += int(ok.sum())
        need_d = np.where((~ok) & (inst.reach[g] >= v - 1e-12), v - sg, np.inf)
        for d in np.unique(need_d[np.isfinite(need_d)]):
            cols.append(d); cost.append(_unit_cost(inst, g, d)); cnt.append(int(ok.sum() + (need_d <= d + 1e-12).sum()) - int(ok.sum()))
            uid.append(ui)
    if base + sum(max(c for c, u in zip(cnt, uid) if u == ui) if ui in uid else 0 for ui in range(len(units))) < r:
        return None
    nv = len(cols)
    Mx = lil_matrix((len(units), nv))
    for i, u in enumerate(uid): Mx[u, i] = 1
    rows = [csr_matrix(-np.array(cnt, float)[None, :]), Mx.tocsr()]
    ubs = np.concatenate([[-(r - base)], np.ones(len(units))]); lbs = -np.inf * np.ones(len(ubs))
    obj = np.array(cost) + 1e-9
    res = _milp(obj, rows, lbs, ubs, np.ones(nv), np.zeros(nv), np.ones(nv))
    if res.x is None: return None
    d = np.zeros(inst.m)
    for i in np.nonzero(res.x > 0.5)[0]:
        g = units[uid[i]]; d[g] = np.minimum(cols[i], inst.u[g])
    return _plan(inst, d)


# ------------------------------------------------------------------ Borda (mean rank == mean win rate) via MCKP-style MILP
def _borda_levels(inst):
    """Per task: sorted candidate levels v (rival score values in [s_j, reach_j - EPS]) -- used by Copeland (singleton tasks)."""
    R, s = inst.R, inst.s
    lev = []
    for j in range(inst.m):
        col = R[:, j]
        lev.append(np.unique(col[(col >= s[j]) & (col <= inst.reach[j] - EPS + 1e-12)]))
    return lev


def solve_borda(inst, mode="depth", k=None, time_limit=TIME_LIMIT, prune=True, groups=None, watch=None, feas_only=False):
    """mode 'depth': min depth; k: depth with at most k units boosted. watch: indices of rivals (rows of R) that must be beaten
    (default all).  Returns plan dict (with 'gap') or None if infeasible."""
    R, s, m = inst.R, inst.s, inst.m
    Nr = R.shape[0]
    b = np.where(s[None, :] > R, 1.0, np.where(s[None, :] == R, 0.5, 0.0))
    gain = 1.0 - b
    Wall = win_credits(inst.S).sum(1); Wt = Wall[inst.t]; Wr = np.delete(Wall, inst.t)
    D = Wr - Wt + 0.5
    cand = np.arange(Nr) if watch is None else np.asarray(watch)
    if D[cand].max() <= 0:
        return dict(_plan(inst, np.zeros(m)), gap=0.0)
    units = _units(inst, groups)
    # per-unit levels
    ulev = []
    for g in units:
        th = _thr(inst, g)                                   # Nr x |g|
        vals = np.unique(th[np.isfinite(th)])
        ulev.append((th, vals))
    nmax = np.zeros(Nr)
    for g, (th, vals) in zip(units, ulev):
        nmax += (gain[:, g] * np.isfinite(th)).sum(1)
    if prune:
        keep, best = [], -np.inf
        for r in cand[np.argsort(-D[cand])]:
            if D[r] > best:
                keep.append(r); best = max(best, D[r] - nmax[r])
        keep = np.array(sorted(keep))
    else:
        keep = cand
    cols, cost, rowcoef, uid = [], [], [], []
    for ui, (g, (th, vals)) in enumerate(zip(units, ulev)):
        if len(vals) == 0: continue
        # P(delta) = sum_j sum_q gain_qj [th_qj <= delta]
        P = np.zeros(len(vals))
        for jj, j in enumerate(g):
            ok = np.isfinite(th[:, jj]); tj = th[ok, jj]; gj = gain[ok, j]
            o = np.argsort(tj); cs = np.concatenate([[0.0], np.cumsum(gj[o])])
            P += cs[np.searchsorted(tj[o], vals + 1e-12, side="right")]
        Ck = np.zeros((len(keep), len(vals)))
        for jj, j in enumerate(g):
            tk = th[keep, jj]                                # |keep|
            Ck += gain[keep, j][:, None] * (tk[:, None] <= vals[None, :] + 1e-12)
        for l, dlt in enumerate(vals):
            cols.append((ui, dlt)); cost.append(_unit_cost(inst, g, dlt)); uid.append(ui)
        rowcoef.append(P[None, :] + Ck)
    nv = len(cols)
    if nv == 0: return None
    C = np.hstack(rowcoef)
    Mx = lil_matrix((len(units), nv))
    for i, u in enumerate(uid): Mx[u, i] = 1
    rows = [csr_matrix(-C), Mx.tocsr()]
    ubs = np.concatenate([-D[keep], np.ones(len(units))]); lbs = -np.inf * np.ones(len(ubs))
    cost = np.array(cost)
    if k is not None:
        rows.append(csr_matrix(np.ones((1, nv)))); ubs = np.append(ubs, k); lbs = np.append(lbs, -np.inf)
    obj = (1e4 + cost) if mode == "breadth" else cost
    if feas_only: obj = np.zeros(nv)
    res = _milp(obj, rows, lbs, ubs, np.ones(nv), np.zeros(nv), np.ones(nv), time_limit)
    if res.x is None: return None
    d = np.zeros(m)
    for i in np.nonzero(res.x > 0.5)[0]:
        g = units[cols[i][0]]; d[g] = np.minimum(cols[i][1], inst.u[g])
    out = _plan(inst, d); out["gap"] = float(getattr(res, "mip_gap", 0.0) or 0.0); out["status"] = int(res.status)
    out["units_touched"] = int((res.x > 0.5).sum())
    return out


# ------------------------------------------------------------------ plurality (# task wins) via MILP over the tasks / bundle levels
def solve_plurality(inst, mode="depth", k=None, time_limit=TIME_LIMIT, groups=None, watch=None, feas_only=False):
    R, s, m = inst.R, inst.s, inst.m
    top = R.max(axis=0)
    Wfull = task_winners(inst.S)
    Wr = np.delete(Wfull, inst.t, axis=0)
    base_t = Wfull[inst.t]; wt0 = base_t.sum(); Wr_tot = Wr.sum(1)
    cand = np.arange(R.shape[0]) if watch is None else np.asarray(watch)
    margin = 1.0 if np.allclose(Wfull, np.round(Wfull)) else 1.0 / 12
    if wt0 > Wr_tot[cand].max():
        return dict(_plan(inst, np.zeros(m)), gap=0.0)
    units = _units(inst, groups)
    cols, cost, uid, coef = [], [], [], []
    thr_task = np.where(s > top, 0.0, np.where(top + EPS - s <= inst.u + 1e-12, np.maximum(top + EPS - s, EPS), np.inf))
    for ui, g in enumerate(units):
        th = thr_task[g]
        for d in np.unique(th[np.isfinite(th) & (th > 0)]):
            won = (th <= d + 1e-12) & (th > 0)                 # tasks of the unit newly won at this level
            gt = ((1.0 - base_t[g]) * won).sum()
            col = gt + (Wr[:, g] * won[None, :]).sum(1)
            cols.append((ui, d)); cost.append(_unit_cost(inst, g, d)); uid.append(ui); coef.append(col)
    nv = len(cols)
    if nv == 0: return None
    C = np.array(coef).T                                       # Nr x nv
    rhs = Wr_tot - wt0 + margin
    Mx = lil_matrix((len(units), nv))
    for i, u in enumerate(uid): Mx[u, i] = 1
    rows = [csr_matrix(-C[cand]), Mx.tocsr()]
    ubs = np.concatenate([-rhs[cand], np.ones(len(units))]); lbs = -np.inf * np.ones(len(ubs))
    cost = np.array(cost)
    if k is not None:
        rows.append(csr_matrix(np.ones((1, nv)))); ubs = np.append(ubs, k); lbs = np.append(lbs, -np.inf)
    obj = (1e4 + cost) if mode == "breadth" else cost
    if feas_only: obj = np.zeros(nv)
    res = _milp(obj, rows, lbs, ubs, np.ones(nv), np.zeros(nv), np.ones(nv), time_limit)
    if res.x is None: return None
    d = np.zeros(m)
    for i in np.nonzero(res.x > 0.5)[0]:
        g = units[cols[i][0]]; d[g] = np.minimum(cols[i][1], inst.u[g])
    out = _plan(inst, d); out["gap"] = float(getattr(res, "mip_gap", 0.0) or 0.0)
    return out


# ------------------------------------------------------------------ Copeland (pairwise majority over tasks) via MILP
def solve_copeland(inst, mode="depth", k=None, time_limit=TIME_LIMIT, feas_only=False):
    """Copeland score = sum over opponents of 1 / 0.5 / 0 for majority / split / minority of tasks (task ties count 0.5).
    t's level choice per task (x_jl) passes the rivals with score <= level; rival q flips when t's credit count c_q crosses m/2."""
    R, s, m = inst.R, inst.s, inst.m
    Nr = R.shape[0]
    b = np.where(s[None, :] > R, 1.0, np.where(s[None, :] == R, 0.5, 0.0))
    gain = 1.0 - b
    c0 = b.sum(1)
    pw = lambda c: np.where(c > m / 2 + 1e-9, 1.0, np.where(np.abs(c - m / 2) < 1e-9, 0.5, 0.0))
    pw0 = pw(c0)
    # Copeland scores of every rival at baseline (including the game against t)
    from .rules import agg_copeland
    C0 = np.delete(agg_copeland(inst.S), inst.t)
    Ct0 = agg_copeland(inst.S)[inst.t]
    if Ct0 > C0.max():
        return dict(_plan(inst, np.zeros(m)), gap=0.0)
    lev = _borda_levels(inst)
    cols, cost, G = [], [], []
    for j in range(m):
        for v in lev[j]:
            cols.append(j); cost.append(v + EPS - s[j]); G.append(gain[:, j] * (R[:, j] <= v))
    nv = len(cols)
    if nv == 0: return None
    G = np.array(G).T                                                   # Nr x nv : credit gain of rival-q comparison
    cost = np.array(cost)
    # max reachable count per rival: best level per task
    cmaxq = c0.copy()
    for j in range(m):
        idx = [i for i in range(nv) if cols[i] == j]
        if idx: cmaxq += G[:, idx].max(axis=1)
    var_r = np.nonzero((pw0 < 1) & (pw(cmaxq) > pw0))[0]               # rivals whose pairwise result can change
    fixed = float(pw0.sum() - pw0[var_r].sum())                          # constant part of sum_q pw_q (others fixed)
    nr = len(var_r)
    if nr == 0: return None
    # variables: x (nv), g1 (nr), g2 (nr);  pw_q = pw0_q + (g1+g2)/2 - ... define directly: pw_q = (g1_q + g2_q)/2 for var rivals
    nX = nv + 2 * nr
    h = 0.5
    rows, ubs = [], []
    # g1_q <= g2_q
    # (a) c_q >= theta*g :  -(sum_i G[q,i] x_i) + theta*g <= c0_q - ... =>  theta*g - G x <= c0_q  (enough counts)
    Gv = G[var_r]
    th1 = m / 2 + h; th2 = m / 2
    A1 = hstack([csr_matrix(-Gv), csr_matrix(np.zeros((nr, nr)) + th1 * np.eye(nr)), csr_matrix((nr, nr))])
    A2 = hstack([csr_matrix(-Gv), csr_matrix((nr, nr)), csr_matrix(th2 * np.eye(nr))])
    A3 = hstack([csr_matrix((nr, nv)), identity(nr, format="csr"), -identity(nr, format="csr")])
    rows += [A1, A2, A3]
    ubs += [c0[var_r], c0[var_r], np.zeros(nr)]
    # (b) at most one level per task
    Mx = lil_matrix((m, nX))
    for i, j in enumerate(cols): Mx[j, i] = 1
    rows.append(Mx.tocsr()); ubs.append(np.ones(m))
    # (c) rival constraints: sum_q pw_q + pw_r >= C0_r + pw0_r + 0.5, with pw_q constant for non-var rivals
    rhs_all = C0 + pw0 + 0.5
    # a rival r is dropped if implied by a kept r': RHS_r <= RHS_r' - 1
    keep, best = [], -np.inf
    for r in np.argsort(-rhs_all):
        if rhs_all[r] > best:
            keep.append(r); best = max(best, rhs_all[r] - 1.0)
    pos = {q: i for i, q in enumerate(var_r)}
    Rc = lil_matrix((len(keep), nX)); rb = np.zeros(len(keep))
    for a_, r in enumerate(keep):
        for i in range(nr):
            Rc[a_, nv + i] = -0.5; Rc[a_, nv + nr + i] = -0.5
        if r in pos:
            Rc[a_, nv + pos[r]] += -0.5; Rc[a_, nv + nr + pos[r]] += -0.5
            rb[a_] = -(rhs_all[r] - fixed - (pw0[r] * 0))                # pw_r (var) counted twice via sum and +pw_r
        else:
            rb[a_] = -(rhs_all[r] - fixed - pw0[r] * 0 - pw0[r])           # pw_r constant = pw0_r (fixed rival)
    rows.append(Rc.tocsr()); ubs.append(rb)
    if k is not None:
        rk = lil_matrix((1, nX)); rk[0, :nv] = 1
        rows.append(rk.tocsr()); ubs.append(np.array([k]))
    ub_all = np.concatenate(ubs); lb_all = -np.inf * np.ones(len(ub_all))
    obj = np.concatenate([(1e4 + cost) if mode == "breadth" else cost, np.zeros(2 * nr)])
    if feas_only: obj = np.zeros(nX)
    res = _milp(obj, rows, lb_all, ub_all, np.ones(nX), np.zeros(nX), np.ones(nX), time_limit)
    if res.x is None: return None
    d = np.zeros(m)
    for i in np.nonzero(res.x[:nv] > 0.5)[0]: d[cols[i]] = cost[i]
    out = _plan(inst, d); out["gap"] = float(getattr(res, "mip_gap", 0.0) or 0.0); out["status"] = int(res.status)
    return out
