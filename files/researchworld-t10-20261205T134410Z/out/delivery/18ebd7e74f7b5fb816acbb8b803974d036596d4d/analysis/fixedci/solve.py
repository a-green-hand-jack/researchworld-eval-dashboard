"""Conditional/unconditional frontier solvers; only exact integer arithmetic certifies."""
from fractions import Fraction
from time import perf_counter

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from .exact import D, Table, exact_dot, repair


def _solve(c, G, h, seconds):
    return linprog(c, A_ub=G, b_ub=h, bounds=(0,1), method='highs-ds', options={
        'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9,
        'time_limit': seconds})


def _lambda(lp):
    # Arbitrary nonnegative rational multipliers are valid, even if LP dual
    # infeasible with its own bound duals. Clip only numerical negative noise.
    return np.asarray([max(0,round(-float(v)*D)) for v in lp.ineqlin.marginals],dtype=object)


def _float_rows(a, W):
    return np.asarray(a, dtype=float)/float(W)


def _positive_likelihood_cols(e,t):
    return np.flatnonzero((e.s<=t)&(t<=e.ub))


def box(e, m, *, oracle=False, seconds=30):
    """Decoupled inclusion LP; compatible width lower bound and audited hull.

    Minimize m q (sum over grid totals), impose -A_t q <= -.95 and q in
    [0,1]. For any lambda >=0, bound by .95 sum(lambda) +
    sum_j min(0,m_j-(A_t^T lambda)_j). Subtract 1 (all nonempty intervals),
    divide by N. m is a coordinatewise lower bound on observation masses.
    """
    start = perf_counter()
    W = e.W
    q = np.zeros((e.N+1,e.X),dtype=np.int64)
    lb = 0
    nonoptimal = []
    for t,a in enumerate(e.blocks):
        ix = _positive_likelihood_cols(e,t)
        aa = a[:,ix]
        v = m[ix]
        # If the risk law has no overlap with the possible observations at
        # this total, accepting them all is optimal without a solver call.
        if not np.any(v):
            q[t,ix] = D
            continue
        if len(ix)==1:
            q[t,ix] = 19*D//20  # final table repair (if needed) is authoritative
            lb += 19*int(v[0])*W
            continue
        lp = _solve(v/D, -_float_rows(aa,W), np.full(len(aa),-.95), seconds)
        if not lp.success:
            nonoptimal.append((t,lp.status,lp.message))
            q[t,ix] = D
            continue
        lam = _lambda(lp)
        slack = v.astype(object)*W - exact_dot(aa.T,lam)
        lb += 19*W*sum(lam) + 20*sum(min(0,g) for g in slack)
        q[t,ix] = np.rint(np.clip(lp.x,0,1)*D).astype(np.int64)
    lower = max(Fraction(0),Fraction(lb-20*W*D,20*W*D*e.N))
    meta = {'box_failed_totals':nonoptimal, 'risk_lower_box':str(lower),
            'box_solve_seconds':perf_counter()-start}
    if oracle:
        return lower, meta
    # A failed total is recorded; accepting it fully doesn't invalidate the hull.
    hull = Table.inverted(e,q)
    # A holey set's objective proxy minus one may be negative at some x.
    proxy = q.sum(axis=0)-D
    hull_diff = hull.d()-proxy
    assert np.all(hull_diff>=0)
    meta['pre_repair_hull_excess_point'] = float((m/D) @ (hull_diff/D/e.N))
    meta['pre_repair_empty_probability_point'] = float((m/D) @ (1-q.max(axis=0)/D))
    table, checked, _ = repair(e,hull)
    return lower, table, meta | checked


class Compact:
    """Sparse endpoint-CDF LP with coefficients represented in exact units.

    One a and one b per observation and interior logical threshold; outside the
    support the CDF values are constants. G rows have common denominator W,
    and h rows have denominator 20W. Variables have box bounds [0,1].
    """
    def __init__(self,e):
        self.e = e
        W = e.W
        X, M = e.X,e.miss
        V = X*M
        self.V = V
        if not M:
            return
        offs = (np.arange(X)*M)[:,None]
        grid = offs+np.arange(M)
        r0 = np.arange(X*(M-1))
        pair = grid[:,:-1].ravel()
        now = np.arange(V)
        r2 = np.arange(V)+2*len(r0)
        row = [r0,r0,r0+len(r0),r0+len(r0),r2,r2]
        col = [pair,pair+1,pair+V,pair+V+1,now,V+now]
        val = [np.full(len(rr),sgn*W,dtype=object) for rr,sgn in zip(row,(1,-1,1,-1,-1,1))]
        rc = len(r2)+2*len(r0)
        h = [[0]*rc]
        for t, aa in enumerate(e.blocks):
            for sign, off, tt in ((-1,0,t),(1,V,t-1)):
                live = np.flatnonzero((e.s<=tt)&(tt<e.ub))
                k,j = np.nonzero(aa[:,live])
                x = live[j]
                row.append(rc+k)
                col.append(off+x*M+tt-e.s[x])
                val.append(sign*aa[k,x].astype(object))
            constants = aa[:,t>=e.ub].astype(object).sum(axis=1)
            h.append(20*constants-19*W)
            rc += len(aa)
        self.r = np.concatenate(row)
        self.c = np.concatenate(col)
        self.val = np.concatenate(val)
        self.h = np.concatenate(h).astype(object)
        self.G = coo_matrix((_float_rows(self.val,W),(self.r,self.c)),shape=(rc,2*V)).tocsc()
        self.hh = np.asarray(self.h,dtype=float)/(20*float(W))
        self.grid = grid

    def solve(self, m, *, seconds=180):
        start = perf_counter()
        e = self.e
        W, V = e.W, self.V
        if not V:
            t,meta,_ = repair(e,Table.logical(e))
            return Fraction(0),t,meta | {'compact_solve_seconds':0., 'status':'census'}
        c = np.tile(np.repeat(m,e.miss),2)
        c[V:] *= -1
        lp = _solve(c/D,self.G,self.hh,seconds)
        meta={'compact_solve_seconds':perf_counter()-start,'status':int(lp.status),'message':lp.message}
        if not lp.success:
            return None,None,meta
        lam = _lambda(lp)
        slack = c.astype(object)*W
        np.add.at(slack,self.c,self.val*lam[self.r])
        value = 20*sum(min(0,v) for v in slack) - sum(self.h*lam)
        lower = max(Fraction(0),Fraction(value,20*W*D*e.N))
        # Projection retains order, then exact audit; only initial feasibility
        # comes from HiGHS. Report actual deployment risk and mix, not lp.fun.
        z = np.rint(D*np.clip(lp.x,0,1)).astype(np.int64)
        aa=np.maximum.accumulate(z[self.grid],axis=1)
        bb=np.minimum(aa,np.maximum.accumulate(z[self.grid+V],axis=1))
        tab = Table.logical(e)
        t = e.s[:,None]+np.arange(e.miss)
        tab.a[t,np.arange(e.X)[:,None]] = aa
        tab.b[t,np.arange(e.X)[:,None]] = bb
        table, checked, _ = repair(e,tab)
        meta.update({'compact_solver_objective':float(lp.fun/e.N),'risk_lower_compact':str(lower)})
        return lower, table, meta | checked


def profile_lr(e):
    """Least favourable composite-null calibration, exact LR tie blocks.

    At each t form score max_{K:t} L_K / max_K L_K. Use the exact integer
    likelihood numerator ratio to group ties; grow nested lower-LR blocks
    until the first block that would violate alpha for any null row. The
    randomized rule uses the largest jointly valid fraction of this block.
    """
    start = perf_counter()
    den = np.max([a.max(axis=0) for a in e.blocks],axis=0)
    qa = np.zeros((e.N+1,e.X),dtype=np.int64)
    qb = np.zeros_like(qa)
    for t,a in enumerate(e.blocks):
        top = a.max(axis=0)
        groups = {}
        for j in np.flatnonzero(top):
            score = Fraction(int(top[j]), int(den[j]))
            groups.setdefault(score,[]).append(j)
        ix = np.flatnonzero(top)
        qa[t,ix] = qb[t,ix] = D
        mass = np.zeros(len(a),dtype=a.dtype)
        for score in sorted(groups):
            j = groups[score]
            delta = a[:,j].sum(axis=1)
            proposed = (mass+delta).astype(object)
            if np.all(20*proposed<=e.W):
                qa[t,j] = qb[t,j] = 0
                mass += delta
                continue
            f = min(Fraction(e.W-20*int(p),20*int(d)) for p,d in zip(mass,delta) if d)
            assert 0<=f<1
            qa[t,j] = D-f.numerator*D//f.denominator  # conservative within exact alpha
            break
    ra, aud1, _ = repair(e,Table.inverted(e,qa))
    rb, aud2, _ = repair(e,Table.inverted(e,qb))
    meta = {'lr_seconds':perf_counter()-start,'lr':aud1,'lr_det':aud2}
    assert not (aud1['mix_cells'] or aud2['mix_cells'])
    return ra,rb,meta
