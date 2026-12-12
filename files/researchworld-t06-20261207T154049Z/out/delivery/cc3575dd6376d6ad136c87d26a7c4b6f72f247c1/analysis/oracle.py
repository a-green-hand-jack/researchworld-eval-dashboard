"""Independent small exhaustive audit: feasible aggregate replacement states via row enumeration."""
from collections import Counter
import itertools as it
import math

import numpy as np
from scipy.optimize import root, minimize

from boards import Row,panel,digest
from bt import Board
from certificate import Pair


def synthetic(key, records, roster=None):
    rows = [Row(digest([key,k]),a,b,y,str(k)) for k,(a,b,y) in enumerate(records)]
    return panel(key,'synthetic',rows,'row',{},roster)


def real_subpanel(B, limit=2):
    # Degree and edge/record identity only, never outcome-based selection.
    deg = Counter(a for r in B.rows for a in (r.a,r.b))
    models = set(sorted(deg,key=lambda x:(-deg[x],x))[:4])
    counts = Counter()
    rows = []
    for r in B.rows:
        if {r.a,r.b} <= models and counts[r.a,r.b]<limit:
            counts[r.a,r.b] += 1
            rows.append(r)
    return panel(B.name+'-oracle',B.family,rows,B.bootstrap_unit,
                 dict(development_only=True, max_records_per_edge=limit))


def states(B,m):
    """Enumerate legal distinct-row alternatives, dedup by twice edge win total change."""
    visited = {}
    for k in range(m+1):
        for ix in it.combinations(range(B.N),k):
            values = [(2-y,) if y!=1 else (0,2) for y in B.yy2[list(ix)]]
            for new in it.product(*values):
                dd = [0]*len(B.edges)
                for r,v in zip(ix,new,strict=True):
                    dd[B.rr[r]] += int(v-B.yy2[r])
                visited.setdefault(tuple(dd),(k,ix,new))
    return visited


def independent(X,n,w,ridge, constraint=None):
    """Solve score equations with centered tanh and HYBR finite-difference solver.

    For the tied oracle use explicit orthonormal coordinates, not the production
    coordinate collapse. The backup optimizer uses analytic BFGS gradients.
    """
    if constraint is None:
        Q = np.eye(X.shape[1])
    else:
        _,_,vh = np.linalg.svd(constraint[None,:], full_matrices=True)
        Q = vh[1:,:].T
    Z = X@Q
    b = Z.T@(w-n/2)
    def fn(t):
        return Z.T@(n/2*np.tanh((Z@t)/2))-b+ridge*t
    def obj(t):
        z = Z@t
        return float(n@np.logaddexp(-z/2,z/2)-b@t+ridge/2*np.dot(t,t))
    zeros = np.zeros(Z.shape[1])
    res = root(fn,zeros,method='hybr',options={'xtol':1e-11,'maxfev':500})
    err = float(np.linalg.norm(fn(res.x)))
    if err > 1e-8:
        tmp = minimize(obj,zeros,jac=fn,method='BFGS',options={'gtol':1e-12,'maxiter':1000})
        nxt = root(fn,tmp.x,method='hybr',options={'xtol':1e-11,'maxfev':500})
        if np.linalg.norm(fn(nxt.x)) < err:
            res = nxt
            err = float(np.linalg.norm(fn(res.x)))
    theta = Q@res.x
    guard = (err + 128*np.finfo(float).eps*(1+sum(n)))/ridge
    if err > 1e-8 or not np.isfinite(theta).all():
        raise ArithmeticError(f'independent solver residual {err}')
    return theta,err,guard,obj(res.x)


def independent_exact_tie(edges,n,w,labels,i,j):
    tally = Counter({k:0 for k in labels})
    schedule = Counter()
    for (a,b),nn,ww in zip(edges,n,w,strict=True):
        centered = int(2*ww-nn)
        tally[a] += centered
        tally[b] -= centered
        schedule[tuple(sorted((a,b)))] += int(nn)
    a,b = labels[i],labels[j]
    return not any(tally.values()) or (tally[a]==tally[b] and all(
        schedule[tuple(sorted((a,k)))] == schedule[tuple(sorted((b,k)))] for k in labels if k not in (a,b)))


def audit(dev):
    fixtures = [
        (synthetic('exact_direct', [('A','B',2)]*4+[('A','B',1)]),1.,3),
        (synthetic('exact_tie_one', [('A','B',2)]*2),1.,2),
        (synthetic('all_tie', [('A','B',1),('A','C',1),('B','C',1)]),1.,2),
        (synthetic('disconnected', [('A','B',2)]*2+[('C','D',2),('C','D',0)],'ABCDE'),1.,2),
        (synthetic('saturating', [('A','B',2)]*55+[('C','D',0)]*41),1e-7,2),
        (synthetic('sparse_bridge', [('A','B',2)]*2+[('B','C',2)]*2+[('B','C',0),('C','D',1)]),1.,2),
        (synthetic('cycle_close', [('A','B',2),('B','C',2),('A','C',0),('A','C',2),('A','B',1)]),1.,2),
        (synthetic('weak_anchor', [('A','B',2)]*3+[('B','C',2),('A','C',1),('C','D',2)]+[('D','E',2)]*4),.1,2),
        *((real_subpanel(p),1.,2) for p in dev.values())]
    per_case, summary = [], []
    for panel_,ridge,m in fixtures:
        B = Board(panel_,ridge)
        X = np.eye(B.design.size)[B.design.a] - np.eye(B.design.size)[B.design.b]
        enum = states(B,m)
        pairs = [Pair(B,i,j) for k,i in enumerate(B.order) for j in B.order[k+1:]]
        rows = []
        failed_bounds = failed_witness = failed_profile_sign = conflict = 0
        for dd,(cost,ix,new) in enum.items():
            w = B.w + np.array(dd)*.5
            theta, residual, guard, obj = independent(X,B.n,w,ridge)
            fit = B.design.fit(B.n,w,B.clean.theta)
            assert fit.status == 'ok', (panel_.name, dd, fit)
            np.testing.assert_allclose(obj,fit.obj,atol=2e-9,rtol=2e-11)
            targets = []
            for p in pairs:
                i,j = p.i,p.j
                gg = float(p.c@theta)
                prod_g = float(p.c@fit.theta)
                ps = B.sign(fit,B.n,w,i,j)
                if abs(gg) > math.sqrt(2)*guard:
                    os = 'strict_lead' if gg>0 else 'strict_overtake'
                elif independent_exact_tie(B.edges,B.n,w,B.ids,i,j):
                    os = 'analytic_exact_tie'
                else:
                    os = 'uncertain'
                conflict += (os in ('strict_overtake','strict_lead') and ps in ('strict_overtake','strict_lead') and os != ps)
                tt, tresid,tguard,_ = independent(X,B.n,w,ridge,p.c)
                prof = float(p.c @ (X.T@(B.n/2*np.tanh((X@tt)/2)-(w-B.n/2)) + ridge*tt)/2)
                # profile derivative Lipschitz w.r.t tied-fit error. This is an oracle
                # tolerance, not a premise of the algorithm under test.
                oer = np.linalg.norm(X.T@((B.n/4)[:,None]*X)+ridge*np.eye(X.shape[1]),2)*tguard/math.sqrt(2)
                ub = p.bounds(cost)
                checks = dict(ub['bounds'])
                if ub['exact_two_entrant_upper'] is not None:
                    checks['exact_two_entrant'] = ub['exact_two_entrant_upper']
                bad = [s for s,v in checks.items() if v is not None and v+oer < prof-1e-12]
                failed_bounds += len(bad)
                failed_profile_sign += ((os=='strict_overtake' and prof < -oer) or
                                        (os=='strict_lead' and prof > oer))
                targets.append(dict(target=[B.ids[i],B.ids[j]],independent_gap=gg,independent_sign=os,
                                    production_gap=prod_g,production_sign=ps, gap_abs_error=abs(gg-prod_g),
                                    independent_profile_derivative=prof, independent_profile_residual=tresid,
                                    independent_profile_guard=float(oer),bounds=checks, violated=bad))
            rows.append(dict(fixture=panel_.name, cost=cost, edits=list(zip(ix,new,strict=True)),
                             state=list(dd),independent_residual=residual,independent_gap_guard=math.sqrt(2)*guard,
                             independent_objective=obj, production=fit.receipt(),targets=targets))
        # Recover all budgets' actual finite witness decisions and exact oracle crossings.
        adjudication = []
        for p in pairs:
            truth = [(r['cost'],t['independent_sign']) for r in rows for t in r['targets']
                     if t['target']==[B.ids[p.i],B.ids[p.j]]]
            for cap in range(m+1):
                budget,_ = p.run(cap)
                q = [s for cost,s in truth if cost<=cap]
                actual = ('overtake' if 'strict_overtake' in q else ('unknown' if 'uncertain' in q else 'non_overtake'))
                wrong_bound = budget['certified_non_overtake'] and actual=='overtake'
                found = [a['arm'] for a in budget['arms'].values() if a['status']=='strict_overtake']
                wrong_witness = bool(found) and actual=='non_overtake'
                failed_bounds += wrong_bound
                failed_witness += wrong_witness
                adjudication.append(dict(target=budget['target'],cap=cap,oracle_status=actual,
                                         certified=budget['certified_non_overtake'],witnesses=found,
                                         false_certificate=wrong_bound,false_witness=wrong_witness))
        tt = [t for row in rows for t in row['targets']]
        summary.append(dict(fixture=panel_.name, source=panel_.family,N=B.N,ridge=ridge,roster=list(B.ids),
                            cap=m,clean_unique=B.eligible,clean_largest_abs_logit=float(max(np.abs(X@B.clean.theta))),
                            states=len(rows), target_states=len(tt), oracle_crossings=sum(t['independent_sign']=='strict_overtake' for t in tt),
                            independent_unknowns=sum(t['independent_sign']=='uncertain' for t in tt),
                            production_unknowns=sum(t['production_sign']=='uncertain' for t in tt),
                            failed_bounds=failed_bounds,false_witnesses=failed_witness,wrong_profile_sign=failed_profile_sign,
                            opposite_guarded_signs=conflict, max_gap_difference=max(t['gap_abs_error'] for t in tt),
                            max_objective_difference=max(abs(r['independent_objective']-r['production']['objective']) for r in rows),
                            adjudication=adjudication))
        per_case.extend(rows)
        assert failed_bounds==failed_witness==failed_profile_sign==conflict==0, summary[-1]
    return per_case,summary
