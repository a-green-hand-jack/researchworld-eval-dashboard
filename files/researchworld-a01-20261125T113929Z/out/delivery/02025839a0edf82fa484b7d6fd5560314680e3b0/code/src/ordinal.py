"""Ordinal rules (Borda / mean-rank, Copeland): exact minimum investment by MILP (HiGHS) over per-task
'levels' (level = lift just above some rival's score), with a lazy rival loop verified by full re-ranking.

Level semantics (infimum): choosing level v on task j means x_j = v + eta, which strictly passes every model
with score <= v on j; cost is c_j(v). Level 'stay' means x_j = s_j (ties stay ties). Admissible v: a rival score with
s_j <= v < u_j (eta <= slack to the ceiling).
"""
import time

import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix, hstack, vstack, lil_matrix

from . import rules as R
from .solvers import _result, INF, ETA


class Levels:
    def __init__(self, inst):
        S, t, s, u = inst.S, inst.t, inst.s, inst.u
        self.inst = inst
        riv = inst.rivals
        SR = S[riv]                       # (M-1) x n
        self.riv = riv
        self.SR = SR
        n = inst.n
        self.task, self.val, self.cost, self.stay = [], [], [], []
        self.P = []                        # t's Borda points at the level
        self.start = np.zeros(n + 1, int)
        for j in range(n):
            col = SR[:, j]
            vs = np.unique(col[(col >= s[j]) & (col < u[j] - 1e-12)])
            lv = [s[j]] + [v for v in vs]  # first is 'stay' (also the level v == s_j if tied)
            # stay
            self.task.append(j); self.val.append(s[j]); self.cost.append(0.0); self.stay.append(True)
            self.P.append(np.sum(col < s[j]) + 0.5 * np.sum(col == s[j]))
            for v in vs:
                self.task.append(j); self.val.append(v); self.cost.append(float(inst.cost_task(j, np.array([v]))[0]))
                self.stay.append(False)
                self.P.append(np.sum(col <= v))
            self.start[j + 1] = len(self.task)
        self.task = np.array(self.task); self.val = np.array(self.val); self.cost = np.array(self.cost)
        self.stay = np.array(self.stay); self.P = np.array(self.P, float)
        self.L = len(self.task)

    def q(self, ridx):
        """rival (index into riv) points from the pair with t at each level (borda): 1 if r above x, .5 tie."""
        sc = self.SR[ridx][self.task]
        above = sc > self.val
        tie = (sc == self.val) & self.stay
        # for a non-stay level x = v+eta: rival above iff sc > v ; tie impossible
        above = np.where(self.stay, sc > self.val, sc > self.val)
        return above.astype(float) + 0.5 * tie

    def sgn(self, ridx):
        """sign(x_j - S_rj) at each level (0 only on stay-ties)."""
        sc = self.SR[ridx][self.task]
        return np.where(self.stay, np.sign(self.val - sc), np.where(sc <= self.val, 1.0, -1.0))

    def x_from(self, y):
        x = self.inst.s.copy()
        for j in range(self.inst.n):
            sl = slice(self.start[j], self.start[j + 1])
            k = np.argmax(y[sl])
            x[j] = self.val[sl][k] + (0.0 if self.stay[sl][k] else ETA)
        return x


def _task_rows(lv, n, nvar_extra=0):
    A = lil_matrix((n, lv.L + nvar_extra))
    for j in range(n):
        A[j, lv.start[j]:lv.start[j + 1]] = 1
    return csr_matrix(A)


def _full_rank_borda(inst, x, eta=ETA):
    S2 = inst.S.copy()
    S2[inst.t] = x
    return R.borda_points(S2), x


def solve_borda(inst, time_limit=120, max_tasks=None, objective="cost", init=60, verbose=False):
    t0 = time.time()
    lv = Levels(inst)
    n, r = inst.n, inst.r
    # Borda of every rival without t's contribution
    Sfull = inst.S
    if "borda" not in inst.cache:
        inst.cache["borda"] = R.borda_points(Sfull)
    bfull = inst.cache["borda"]
    q0 = np.zeros(len(lv.riv))
    # contribution of t to rival i: 1 if rival above t, .5 tie, else 0, summed over tasks (original s)
    contrib = (lv.SR > inst.s[None, :]).sum(1) + 0.5 * (lv.SR == inst.s[None, :]).sum(1)
    Bm = bfull[lv.riv] - contrib
    c = lv.cost.copy() if objective == "cost" else (~lv.stay).astype(float)
    order = np.argsort(-bfull[lv.riv])
    cur = list(order[: init + r])
    rows, lo, hi = [], [], []
    Aeq = _task_rows(lv, n)
    its = 0
    best = None
    while True:
        its += 1
        k = len(cur)
        nz = k if r > 1 else 0
        # vars: y (L) , z (nz)
        A_task = hstack([Aeq, csr_matrix((n, nz))]).tocsr()
        cons = [LinearConstraint(A_task, 1, 1)]
        rowsA = []
        lbs = []
        for a, ridx in enumerate(cur):
            coef = lv.P - lv.q(ridx)
            row = np.concatenate([coef, np.zeros(nz)])
            lb = Bm[ridx] + 0.25
            if r > 1:
                row[lv.L + a] = len(lv.riv) + n + 2
                # diff >= lb - BIG*z  -> diff + BIG z >= lb
            rowsA.append(row)
            lbs.append(lb)
        cons.append(LinearConstraint(csr_matrix(np.array(rowsA)), np.array(lbs), np.inf))
        if r > 1:
            rz = np.concatenate([np.zeros(lv.L), np.ones(nz)])
            cons.append(LinearConstraint(csr_matrix(rz[None, :]), 0, r - 1))
        if max_tasks is not None:
            rm = np.concatenate([(~lv.stay).astype(float), np.zeros(nz)])
            cons.append(LinearConstraint(csr_matrix(rm[None, :]), 0, max_tasks))
        cc = np.concatenate([c, np.zeros(nz)])
        integ = np.ones(lv.L + nz)
        res = milp(cc, constraints=cons, integrality=integ, bounds=Bounds(0, 1),
                   options=dict(time_limit=max(time_limit - (time.time() - t0), 5), mip_rel_gap=1e-7))
        if res.x is None:
            return _result(inst, inst.s, INF, status=res.status, iters=its, lb=INF)
        y = np.round(res.x[: lv.L])
        x = lv.x_from(y)
        b, _ = _full_rank_borda(inst, x)
        bt = b[inst.t]
        rival_b = np.delete(b, inst.t)
        viol = np.where(rival_b >= bt)[0]
        if len(viol) <= r - 1:
            cost = float(inst.cost_vec(x))
            return _result(inst, x, cost, iters=its, n_rivals=len(cur), mip_gap=getattr(res, "mip_gap", None),
                           lb=float(getattr(res, "mip_dual_bound", np.nan)), status=res.status,
                           touched=int(np.sum(x > inst.s + 1e-15)), seconds=time.time() - t0)
        new = [v for v in viol if v not in cur]
        if not new:
            # numerical / tie issue: add the strongest ones anyway
            return _result(inst, x, INF, status="lazy-stall", iters=its)
        # add most violating up to 40
        new = sorted(new, key=lambda v: -rival_b[v])[:40]
        cur += new
        if time.time() - t0 > time_limit:
            return _result(inst, x, INF, status="timeout", iters=its)


def _copeland_all(inst, x, eta=ETA):
    return R.copeland_after(inst.cache["W"], inst.cache["C"], inst.S, inst.t, x), None


def solve_copeland(inst, time_limit=300, max_tasks=None, objective="cost", init=40, verbose=False):
    t0 = time.time()
    lv = Levels(inst)
    n, r = inst.n, inst.r
    nr = len(lv.riv)
    S = inst.S
    if "W" not in inst.cache:
        inst.cache["W"] = R.pairwise_W(S)
        inst.cache["C"] = R.copeland_from_W(inst.cache["W"])
    Wfull, Cfull = inst.cache["W"], inst.cache["C"]
    wt = Wfull[inst.t, lv.riv]                    # t vs rival: sum sign
    # rival points without t
    cr_t = np.where(wt > 0, 0.0, np.where(wt == 0, 0.5, 1.0))   # r's points from pair with t
    Cm = Cfull[lv.riv] - cr_t
    # unbeaten rivals (not strictly beaten): need b,w variables; beaten ones are constants (b=w=1)
    nb = np.where(wt <= 0)[0]
    nbeat = int(np.sum(wt > 0))
    U = len(nb)
    pos = {int(i): a for a, i in enumerate(nb)}
    D = np.stack([lv.sgn(i) for i in nb]) if U else np.zeros((0, lv.L))
    # constraint: d_i = D_i . y ;   b_i=1 => d_i >= 1 ;  w_i=1 => d_i >= 0
    Bn = n + 1
    c = lv.cost.copy() if objective == "cost" else (~lv.stay).astype(float)
    Aeq = _task_rows(lv, n)
    # variable layout: y (L) | b (U) | w (U) | z (nz)
    order = np.argsort(-Cfull[lv.riv])
    cur = list(order[: init + r])
    its = 0
    while True:
        its += 1
        nz = len(cur) if r > 1 else 0
        nv = lv.L + 2 * U + nz
        rows, lo, hi = [], [], []
        def add(row, l, h):
            rows.append(row); lo.append(l); hi.append(h)
        # task choice
        A_task = hstack([Aeq, csr_matrix((n, 2 * U + nz))]).tocsr()
        cons = [LinearConstraint(A_task, 1, 1)]
        dense = []
        L_ = lv.L
        for a in range(U):
            # d >= 1 - Bn(1-b)  ->  D y - Bn b >= 1 - Bn
            row = np.zeros(nv); row[:L_] = D[a]; row[L_ + a] = -Bn
            dense.append((row, 1 - Bn, np.inf))
            # d >= 0 - Bn(1-w)  -> D y - Bn w >= -Bn   (tie or better)
            row = np.zeros(nv); row[:L_] = D[a]; row[L_ + U + a] = -Bn
            dense.append((row, -Bn + 0.0, np.inf))
            # b <= w
            row = np.zeros(nv); row[L_ + a] = 1; row[L_ + U + a] = -1
            dense.append((row, -np.inf, 0))
        # rival constraints
        for zi, ridx in enumerate(cur):
            row = np.zeros(nv)
            # t points = nbeat + 0.5 sum (b+w) ; rival points = Cm + (1 - 0.5(b_r+w_r)) if r unbeaten else Cm + cr_t(const)
            row[L_: L_ + U] = 0.5
            row[L_ + U: L_ + 2 * U] = 0.5
            const_t = nbeat * 1.0
            if ridx in pos:
                a = pos[ridx]
                row[L_ + a] += 0.5
                row[L_ + U + a] += 0.5
                rhs = Cm[ridx] + 1.0 + 0.25 - const_t
            else:
                rhs = Cm[ridx] + cr_t[ridx] + 0.25 - const_t
            if r > 1:
                row[L_ + 2 * U + zi] = nr + 2
            dense.append((row, rhs, np.inf))
        if r > 1:
            rz = np.zeros(nv); rz[L_ + 2 * U:] = 1
            dense.append((rz, 0, r - 1))
        if max_tasks is not None:
            rm = np.zeros(nv); rm[:L_] = (~lv.stay).astype(float)
            dense.append((rm, 0, max_tasks))
        Ad = csr_matrix(np.array([d[0] for d in dense]))
        cons.append(LinearConstraint(Ad, np.array([d[1] for d in dense]), np.array([d[2] for d in dense])))
        cc = np.concatenate([c, np.zeros(2 * U + nz)])
        res = milp(cc, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
                   options=dict(time_limit=max(time_limit - (time.time() - t0), 5), mip_rel_gap=1e-7))
        if res.x is None:
            return _result(inst, inst.s, INF, status=res.status, iters=its)
        y = np.round(res.x[:L_])
        x = lv.x_from(y)
        cop, W2 = _copeland_all(inst, x)
        ct = cop[inst.t]
        rb = np.delete(cop, inst.t)
        viol = np.where(rb >= ct)[0]
        if len(viol) <= r - 1:
            return _result(inst, x, float(inst.cost_vec(x)), iters=its, n_rivals=len(cur),
                           lb=float(getattr(res, "mip_dual_bound", np.nan)), status=res.status,
                           mip_gap=getattr(res, "mip_gap", None),
                           touched=int(np.sum(x > inst.s + 1e-15)), seconds=time.time() - t0)
        new = [v for v in viol if v not in cur]
        if not new:
            return _result(inst, x, INF, status="lazy-stall", iters=its)
        cur += sorted(new, key=lambda v: -rb[v])[:40]
        if time.time() - t0 > time_limit:
            return _result(inst, x, INF, status="timeout", iters=its)
