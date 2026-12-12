"""Bundle-constrained plans on a fine board (R9, same-rule comparison of free vs bundled).

A bundled plan lifts every task of a bundle (here: the sub-tasks of one OLLB benchmark) by the same amount x_b; a task that would pass
the ceiling is clipped (delta_j = min(x_b, ceil_j - S_tj)).  The rule is applied to all m tasks, exactly as in the free problem.  Cost: sum_b x_b
(benchmark-mean points, nominal; cost_real = sum_b mean_{j in b} delta_j is the free unit, smaller when a ceiling clips).  Every plan the free solver can choose with delta_j = min(x_b, c_j) costs no more in the free unit
(sum_b mean_{j in b} delta_j <= sum_b x_b), so free <= bundled holds by construction.
Exact: aggregate rules by an LP over (x_b, delta_j); median/min, plurality, Borda and Copeland by the MILPs of solvers.py with the
task boosts replaced by x_{b(j)} (binaries "the target passes rival i / the level L on task j" force x_{b(j)} >= the distance).
Every returned plan is re-checked with rules.is_first on the modified score matrix.
"""
import time
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, vstack, coo_matrix
from . import rules as R
from .solvers import _run_milp, _gap, _status, EPS_TASK, EPS_AGG, INF


def _finish(S, t, rule, x, groups, caps, rivals, rkw, status, gap, t0):
    delta = np.minimum(np.asarray(x, float)[groups], caps)
    delta[delta < 1e-9] = 0.0
    S2 = S.copy(); S2[t] = S2[t] + delta
    ok = bool(R.is_first(S2, t, rule, rivals, eps_agg=EPS_AGG, **rkw))
    return dict(rule=rule, feasible=True, status=status, x=np.asarray(x, float), delta=delta, cost_bundle=float(np.sum(x)), cost_real=float(sum(delta[groups == b].mean() for b in range(int(groups.max()) + 1))), depth=float(delta.sum()),
                breadth=int((delta > 0).sum()), verified=ok, mip_gap=gap, seconds=time.time() - t0)


def _infeasible(status, t0, gap=None):
    return dict(feasible=False, status=status, x=None, delta=None, cost_bundle=INF, cost_real=INF, depth=INF, breadth=None, verified=True, mip_gap=gap, seconds=time.time() - t0)


def price_bundled(rule, S, t, B, groups, *, ceil=100.0, rivals=None, w=None, sigma=None, time_limit=30.0, max_iter=40):
    """rule in mean (weights w, default flat), zmean, median, min, borda, plurality, copeland."""
    t0 = time.time()
    S = np.asarray(S, float); N, m = S.shape
    groups = np.asarray(groups); nb = int(groups.max()) + 1
    rivals = np.delete(np.arange(N), t) if rivals is None else np.array([i for i in rivals if i != t])
    caps = np.minimum(B, ceil - S[t])
    rkw = {}
    if rule == "mean":
        wts = np.ones(m) / m if w is None else np.asarray(w, float) / np.sum(w)
        if w is not None: rkw = dict(w=w)
    elif rule == "zmean":
        sg = S.std(axis=0) if sigma is None else np.asarray(sigma, float)
        wts = 1.0 / (m * sg); rkw = dict(sigma=sg)
    if rule in ("mean", "zmean"):
        A = R.scores(S, rule, **rkw)
        G = float(A[rivals].max() + EPS_AGG - A[t])
        if G <= 0: return _finish(S, t, rule, np.zeros(nb), groups, caps, rivals, rkw, "already_first", 0.0, t0)
        # variables: x (nb) | delta (m); min sum x  s.t.  wts.delta >= G, delta_j <= x_b(j), delta_j <= caps_j, x_b <= B
        c = np.concatenate([np.ones(nb), np.zeros(m)])
        Aub = np.zeros((m + 1, nb + m)); bub = np.zeros(m + 1)
        Aub[:m, nb:] = np.eye(m); Aub[np.arange(m), groups] = -1.0
        Aub[m, nb:] = -wts; bub[m] = -G
        bounds = [(0, B)] * nb + [(0, c_) for c_ in caps]
        res = linprog(c, A_ub=Aub, b_ub=bub, bounds=bounds, method="highs")
        if res.status != 0: return _infeasible("infeasible", t0)
        return _finish(S, t, rule, np.where(res.x[:nb] > 0, res.x[:nb] + 1e-9, 0.0), groups, caps, rivals, rkw, "optimal", 0.0, t0)

    if R.is_first(S, t, rule, rivals):
        return _finish(S, t, rule, np.zeros(nb), groups, caps, rivals, rkw, "already_first", 0.0, t0)
    kw = dict(S=S, t=t, rule=rule, groups=groups, caps=caps, rivals=rivals, rkw=rkw, t0=t0)

    if rule in ("median", "min"):
        r = (m + 1) // 2 if rule == "median" else m
        assert rule == "min" or m % 2 == 1
        V = R.scores(S, "quantile", r=r)[rivals].max() + EPS_AGG
        s = S[t]; need = r - int((s >= V - 1e-12).sum())
        d = V - s
        cand = np.where((s < V - 1e-12) & (d <= caps + 1e-12))[0]; mc = len(cand)
        if mc < need: return _infeasible("infeasible", t0)
        # vars: p (mc, binary) | x (nb)
        A = lil_rows(mc + nb, [([(k, 1.0) for k in range(mc)], need, np.inf)] +
                     [([(mc + groups[j], 1.0), (k, -d[j])], 0.0, np.inf) for k, j in enumerate(cand)])
        return _milp_bundle(A, mc, nb, B, time_limit, lambda x, st, gp: _finish(x=x, status=st, gap=gp, **kw), t0, need_of=(cand, d[cand], groups[cand]))

    if rule == "plurality":
        others = np.delete(np.arange(N), t)
        top_oth = S[others].max(axis=0)
        t_wins = S[t] > top_oth
        d = top_oth - S[t] + EPS_TASK
        cand = np.where((~t_wins) & (d <= caps + 1e-12))[0]; mc = len(cand)
        if mc == 0: return _infeasible("infeasible", t0)
        best_all = S.max(axis=0); uniq = (S == best_all).sum(axis=0) == 1
        owner = np.where(uniq, S.argmax(axis=0), -1)
        wins_t0 = float(t_wins.sum())
        seen = {}
        for i in rivals:
            coef = np.array([1.0 + (owner[j] == i) for j in cand]); lb = 1.0 + float((owner == i).sum()) - wins_t0
            seen[(tuple(coef), lb)] = (coef, lb)
        rows = [([(k, cf[k]) for k in range(mc)], lb, np.inf) for cf, lb in seen.values()]
        rows += [([(mc + groups[j], 1.0), (k, -d[j])], 0.0, np.inf) for k, j in enumerate(cand)]
        return _milp_bundle(lil_rows(mc + nb, rows), mc, nb, B, time_limit, lambda x, st, gp: _finish(x=x, status=st, gap=gp, **kw), t0, need_of=(cand, d[cand], groups[cand]))

    if rule == "borda":
        others = np.delete(np.arange(N), t)
        A0 = R.borda_scores(S)
        lev_task, lev_d, lev_du, lev_v = [], [], [], []
        for j in range(m):
            col = S[others, j]
            vs = np.unique(col[(col >= S[t, j] - 1e-12) & (col - S[t, j] + EPS_TASK <= caps[j] + 1e-12)])
            if len(vs) == 0: continue
            srt = np.sort(col)
            lo_, hi_ = np.searchsorted(srt, S[t, j], side="left"), np.searchsorted(srt, S[t, j], side="right")
            u0 = lo_ + 0.5 * (hi_ - lo_)
            for v in vs:
                L = v + EPS_TASK
                lev_task.append(j); lev_d.append(L - S[t, j]); lev_v.append(v); lev_du.append(np.searchsorted(srt, L, side="left") - u0)
        nL = len(lev_task)
        if nL == 0: return _infeasible("infeasible", t0)
        lev_task = np.array(lev_task); lev_d = np.array(lev_d); lev_du = np.array(lev_du, float); lev_v = np.array(lev_v)
        # vars: q (nL, binary) | x (nb); rows: one level per task, x_b >= lev_d q, lazy rival rows
        Gfull = coo_matrix((np.ones(nL), (lev_task, np.arange(nL))), shape=(m, nL + nb)).tocsr()
        Lk = coo_matrix((np.concatenate([np.ones(nL), -lev_d]), (np.concatenate([np.arange(nL)] * 2), np.concatenate([nL + groups[lev_task], np.arange(nL)]))), shape=(nL, nL + nb)).tocsr()
        c = np.concatenate([np.zeros(nL), np.ones(nb)])
        active = list(np.array(rivals)[np.argsort(-A0[rivals])[:3]]); seen_r = set(active)
        for it in range(max_iter):
            rows, lbs = [], []
            for i in active:
                si = S[i, lev_task]; st_ = S[t, lev_task]
                wgt = np.where(si > st_ + 1e-12, 1.0, np.where(np.abs(si - st_) <= 1e-12, 0.5, 0.0))
                rows.append(np.concatenate([lev_du + wgt * (si <= lev_v + 1e-12), np.zeros(nb)])); lbs.append(0.5 - (A0[t] - A0[i]))
            Af = vstack([Gfull, Lk, csr_matrix(np.vstack(rows))]).tocsr()
            lb = np.concatenate([np.zeros(m), np.zeros(nL), lbs]); ub = np.concatenate([np.ones(m), np.full(nL, np.inf), np.full(len(lbs), np.inf)])
            integ = np.concatenate([np.ones(nL), np.zeros(nb)])
            res = _run_milp(c, Af, lb, ub, integ, np.zeros(nL + nb), np.concatenate([np.ones(nL), np.full(nb, float(B))]), time_limit)
            st = _status(res, t0)
            if res.x is None: return _infeasible(st, t0)
            xb = np.zeros(nb)
            for l in np.where(res.x[:nL] > 0.5)[0]: xb[groups[lev_task[l]]] = max(xb[groups[lev_task[l]]], lev_d[l])
            xb = np.where(xb > 0, xb + 1e-9, 0.0)
            delta = np.minimum(xb[groups], caps)
            S2 = S.copy(); S2[t] += delta
            A2 = R.borda_scores(S2)
            viol = [i for i in rivals if A2[i] >= A2[t] - 1e-9 and i not in seen_r]
            if not viol: return _finish(x=xb, status=st, gap=_gap(res), **kw)
            viol = sorted(viol, key=lambda i: -A2[i])[:8]; active += viol; seen_r.update(viol)
        return _finish(x=xb, status="lazy_iter_limit", gap=None, **kw)

    if rule == "copeland":
        C0 = R.copeland_cached(S)
        others = np.delete(np.arange(N), t)
        win = (S[t][None, :] > S[others]).sum(1); los = (S[t][None, :] < S[others]).sum(1)
        D0 = (win - los).astype(float)
        pos = {int(i): k for k, i in enumerate(others)}
        beaten = D0 > 0
        U0 = np.where(~beaten)[0]; nU = len(U0)
        out_rt = np.where(D0 > 0, 0.0, np.where(D0 == 0, 0.5, 1.0))
        base = C0[others] - out_rt
        C_beat0 = float(beaten.sum())
        pairs = []
        for ui, k in enumerate(U0):
            i = others[k]
            for j in range(m):
                if S[i, j] >= S[t, j] - 1e-12 and S[i, j] - S[t, j] + EPS_TASK <= caps[j] + 1e-12:
                    pairs.append((ui, j, S[i, j] - S[t, j] + EPS_TASK, 2.0 if S[i, j] > S[t, j] + 1e-12 else 1.0))
        nP = len(pairs)
        nv = nb + nP + 2 * nU
        iy, iW, iT = nb, nb + nP, nb + nP + nU
        rows = []
        for p, (ui, j, d, a) in enumerate(pairs): rows.append(([(groups[j], 1.0), (iy + p, -d)], 0.0, np.inf))
        by_u = [[] for _ in range(nU)]
        for p, (ui, j, d, a) in enumerate(pairs): by_u[ui].append((iy + p, a))
        for ui in range(nU):
            Dk = D0[U0[ui]]
            rows.append((by_u[ui] + [(iW + ui, -(1.0 - Dk)), (iT + ui, Dk)], 0.0, np.inf))
            rows.append(([(iW + ui, 1.0), (iT + ui, 1.0)], -np.inf, 1.0))
        tot = [(iW + ui, 1.0) for ui in range(nU)] + [(iT + ui, 0.5) for ui in range(nU)]
        rb = [pos[int(i)] for i in rivals if beaten[pos[int(i)]]]
        if rb: rows.append((tot, base[rb].max() + 0.5 - C_beat0, np.inf))
        for i in rivals:
            k = pos[int(i)]
            if not beaten[k]:
                ui = int(np.where(U0 == k)[0][0])
                rows.append((tot + [(iW + ui, 1.0), (iT + ui, 0.5)], base[k] + 1.0 + 0.5 - C_beat0, np.inf))
        ri, rj, vals, lbs, ubs = [], [], [], [], []
        for r_, (co, lb, ub) in enumerate(rows):
            for j_, v_ in co: ri.append(r_); rj.append(j_); vals.append(v_)
            lbs.append(lb); ubs.append(ub)
        A = csr_matrix((vals, (ri, rj)), shape=(len(rows), nv))
        cvec = np.zeros(nv); cvec[:nb] = 1.0
        integ = np.zeros(nv); integ[iy:] = 1
        res = _run_milp(cvec, A, np.array(lbs), np.array(ubs), integ, np.zeros(nv), np.concatenate([np.full(nb, float(B)), np.ones(nv - nb)]), time_limit)
        st = _status(res, t0)
        if res.x is None: return _infeasible(st, t0)
        need = np.zeros(nb)
        for p, (ui, j, d, a) in enumerate(pairs):
            if res.x[iy + p] > 0.5: need[groups[j]] = max(need[groups[j]], d)
        return _finish(x=np.where(need > 0, need + 1e-9, 0.0), status=st, gap=_gap(res), **kw)
    raise ValueError(rule)


def lil_rows(nv, rows):
    ri, rj, vals, lbs, ubs = [], [], [], [], []
    for r_, (co, lb, ub) in enumerate(rows):
        for j_, v_ in co: ri.append(r_); rj.append(j_); vals.append(v_)
        lbs.append(lb); ubs.append(ub)
    return csr_matrix((vals, (ri, rj)), shape=(len(rows), nv)), np.array(lbs), np.array(ubs)


def _milp_bundle(Alu, mc, nb, B, time_limit, mk, t0, need_of):
    """x_b is recomputed from the binaries (the largest distance of a selected task in the bundle), so an integrality tolerance cannot leave a plan short of a rival."""
    A, lb, ub = Alu
    c = np.concatenate([np.zeros(mc), np.ones(nb)])
    integ = np.concatenate([np.ones(mc), np.zeros(nb)])
    res = _run_milp(c, A, lb, ub, integ, np.zeros(mc + nb), np.concatenate([np.ones(mc), np.full(nb, float(B))]), time_limit)
    st = _status(res, t0)
    if res.x is None: return _infeasible(st, t0)
    _, dd, gg = need_of
    need = np.zeros(nb)
    for k in np.where(res.x[:mc] > 0.5)[0]: need[gg[k]] = max(need[gg[k]], dd[k])
    return mk(np.where(need > 0, need + 1e-9, 0.0), st, _gap(res))
