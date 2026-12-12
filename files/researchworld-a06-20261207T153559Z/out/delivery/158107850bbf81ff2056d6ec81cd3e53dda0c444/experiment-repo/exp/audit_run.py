"""One same-winner audit block: information-restricted sampling and cost comparisons."""
from hashlib import sha256

import numpy as np

from .audit import (budget_map,identity_record,oracle,partial_stratified,quotas,srs_observed,
                    stratified_observed,stratified_var)
from .sizing import truth_bin

ANCHOR = {'B-PLAN','B-PROP','B-CACHE','B-CACHE-RAW','B-SCALAR'}
CACHE = {'B-PLAN','B-PROP','B-CACHE','B-CACHE-RAW'}
RULES = {'B-PLAN':('split','joint'),'B-PROP':('split','joint'),
         'B-CACHE':('split','signed'),'B-FRESH':('split','signed'),
         'B-CACHE-RAW':('single',),'B-SCALAR':('single',),'B-ABS':()}


def call_grid(N,m):
    return sorted(set([64,128,m,2*m,N-1,N,N+128,N+m,2*N]))


def spec(N,m,*,frontier=True):
    for method in ['B-PLAN','B-PROP','B-CACHE','B-CACHE-RAW','B-FRESH','B-ABS','B-SCALAR']:
        cache='warm' if method in CACHE else 'scalar' if method=='B-SCALAR' else 'none'
        cost=2*m if method=='B-FRESH' else m
        yield 'matched_m',cache,method,cost,m
    if frontier:
        for C in call_grid(N,m):
            b=budget_map(N,C)
            for method in ['B-PLAN','B-PROP','B-CACHE','B-CACHE-RAW','B-FRESH','B-ABS','B-SCALAR']:
                info='warm' if method in CACHE else 'warm_scalar' if method=='B-SCALAR' else 'none'
                size=b['warm'] if method in CACHE else b[{'B-SCALAR':'scalar','B-ABS':'abs','B-FRESH':'paired'}[method]]
                yield 'frontier',info,method,C,size
            for method in ['B-PLAN','B-PROP','B-CACHE','B-SCALAR']:
                yield 'frontier','cold_scalar' if method=='B-SCALAR' else 'cold',method,C,b['cold']


def sampled_hash(arrays):
    return sha256(b''.join(np.asarray(a,dtype='<i4').tobytes()+b'/' for a in arrays)).hexdigest()


def conservative_srs(N,N1,w,b,method,identity):
    lower_hi=np.where(w<0,0,w)
    upper_hi=np.where(w<0,1,w)
    low_b=None if b is None else np.where(b<0,1,b)
    high_b=None if b is None else np.where(b<0,0,b)
    low=srs_observed(N,N1,lower_hi,low_b,method,identity=identity)
    hi=srs_observed(N,N1,upper_hi,high_b,method,identity=identity)
    out={'actual_calls':low['actual_calls']}
    for e in ('a','d'):
        if f'{e}_lo' in low:
            out[f'{e}_lo']=low[f'{e}_lo']
            out[f'{e}_hi']=hi[f'{e}_hi']
            out[f'est_{e}_range']=[low[f'est_{e}'],hi[f'est_{e}']]
            if abs(hi[f'est_{e}']-low[f'est_{e}'])<1e-15:
                out[f'est_{e}']=low[f'est_{e}']
    for rule in RULES[method]:
        out[rule]=low[rule] if low[rule]==hi[rule] else 'unresolved'
    return out


def audit_block(S,F,w,rank,*,cell,draw,m,search_n,K,frontier=True):
    """Returns audit and oracle rows. Pass only the already selected winner.

    F holds the evaluator matrix, never a selector input. The seven reporting
    methods below are pure statistics over the queried outcomes/allowed anchor.
    The full winner column is used only *after* reports for scoring and oracle.
    """
    N=len(F)
    bF=F[:,0]
    valid_cache=bool(np.all(bF>=0))
    # Boundary for any itemwise cache methods. B-FRESH never receives this total.
    N1=int(bF.sum()) if valid_cache else None
    Nh=(N-N1,N1) if valid_cache else None
    groups=tuple(rank[bF[rank]==h] for h in (0,1)) if valid_cache else None
    SB=S[:,0] if w is not None else None
    SW=S[:,w] if w is not None else None
    variants={}
    rows=[]
    for slice_,cache,method,C,budget in spec(N,m,frontier=frontier):
        row={'cell':cell,'search_draw':draw,'n':search_n,'K':K,'N':N,'method':method,'slice':slice_,
             'cache':cache,'cap_calls':C,'m':budget,'matched_m':m,'winner':w,'status':'ok','actual_calls':0}
        has_anchor=method in ANCHOR
        cold=cache.startswith('cold')
        if w is None:
            row.update(status='unresolved_missing_search',reason='ambiguous_winner')
        elif has_anchor and not valid_cache:
            row.update(status='unavailable',reason='unverified_anchor')
        elif budget is None or budget==0 and not (has_anchor and w==0):
            row.update(status='unavailable',reason='insufficient_call_budget')
        elif has_anchor and w==0:
            row |= identity_record(N,N1,method)
        else:
            key=(method,budget)
            if key not in variants:
                if method in ('B-PROP','B-PLAN'):
                    if method=='B-PLAN' and (np.any(SB<0) or np.any(SW<0)):
                        variants[key]={'status':'unavailable','reason':'unknown_search_outcome_for_allocation'}
                    else:
                        q=quotas(Nh,budget,(SB,SW) if method=='B-PLAN' else None)
                        if q is None:
                            variants[key]={'status':'unavailable','reason':'empty_nonempty_stratum_budget'}
                        else:
                            sampled=[a[:u] for a,u in zip(groups,q)]
                            val=[F[a,w] for a in sampled]
                            x=tuple(int(np.sum(vals==1)) for vals in val)
                            hi=tuple(int(np.sum(vals!=0)) for vals in val)
                            extra={'m0':q[0],'m1':q[1],'x0':x[0],'x1':x[1],
                                   'actual_calls':budget,'sample_hash':sampled_hash(sampled)}
                            if x==hi:
                                variants[key]=stratified_observed(Nh,q,x)|extra
                            else:
                                variants[key]=partial_stratified(Nh,q,x,hi)|extra|{'status':'partial_missing_audit'}
                else:
                    sampled=rank[:budget]
                    wscore=F[sampled,w]
                    bscore=bF[sampled] if method in ('B-FRESH','B-CACHE') else None
                    if np.any(wscore<0) or bscore is not None and np.any(bscore<0):
                        est=conservative_srs(N,N1 if has_anchor else None,wscore,bscore,method,w==0)
                        est['status']='partial_missing_audit'
                    else:
                        est=srs_observed(N,N1 if has_anchor else None,wscore,bscore,method,identity=w==0)
                    variants[key]=est|{'sample_hash':sampled_hash([sampled])}
            row |= variants[key]
        row['build_calls']=(N if cold and row['status']!='unavailable' and w is not None else 0)
        row['total_calls']=row['actual_calls']+row['build_calls']
        if row['total_calls']>C:
            raise AssertionError('call contract exceeded')
        for rule in RULES[method]:
            if rule not in row:
                row[rule]='unavailable' if row['status']=='unavailable' else 'unresolved'
        rows.append(row)
    # Evaluator only: census truth and variance headroom, never a deployable arm.
    diagn={'cell':cell,'search_draw':draw,'matched_m':m,'winner':w,'N':N,'n':search_n,'K':K}
    abs_true=win_count=diff_count=None
    if w is not None and np.all(F[:,w]>=0):
        win_count=int(F[:,w].sum())
        abs_true=win_count/N
    if w==0:
        diff_count=0
    elif valid_cache and win_count is not None:
        diff_count=win_count-N1
    if valid_cache and win_count is not None:
        Ts=tuple(int(F[a,w].sum()) for a in groups)
        q0=quotas(Nh,m)
        q1=quotas(Nh,m,(SB,SW)) if not (np.any(SB<0) or np.any(SW<0)) else None
        qo,vo=oracle(Nh,m,Ts)
        diagn.update(N1=N1,T0=Ts[0],T1=Ts[1],oracle_m0=qo[0],var_oracle=vo,
                     prop_m0=q0[0],var_prop=stratified_var(Nh,q0,Ts),
                     plan_m0=q1[0] if q1 else None,var_plan=stratified_var(Nh,q1,Ts) if q1 else None)
    for r in rows:
        # Geometry of cache/proxy is not a decision input; attach for summaries.
        r.update(target_a=abs_true,target_d=diff_count/N if diff_count is not None else None,
                 gain_count_F=diff_count,truth_bin=truth_bin(diff_count,N,w) if diff_count is not None else 'unknown',
                 actionable=(50*diff_count>N) if diff_count is not None else None)
    return rows,diagn
