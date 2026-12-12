"""Exhaust all allowed tiny edit assignments, quotienting only by sufficient score."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import time

import mpmath as mp
import numpy as np
import pandas as pd

from .audit import Auditor, METHODS, decision
from .data import Schedule

SEED=127018


def scenario(name,m,triples):
    r=np.asarray(triples,dtype=int)
    assert np.all(r[:,0]<r[:,1]) and len(r)<=10
    return Schedule(name,tuple(f'model_{i}' for i in range(m)),r[:,0],r[:,1],r[:,2],np.arange(len(r)))


def fixtures():
    return [scenario('boundary_no_direct',3,[(0,2,2)]*2+[(0,2,1),(1,2,2),(1,2,0),(1,2,1)]),
            scenario('boundary_direct',2,[(0,1,2)]*3+[(0,1,0)]),
            scenario('half_swing_only',3,[(0,2,1)]*3+[(1,2,0),(1,2,1),(1,2,1)]),
            scenario('disconnected',4,[(0,1,2),(0,1,2),(2,3,0),(2,3,1)]),
            scenario('exact_zero_unbalanced',4,[(0,2,2),(1,3,0),(2,3,2),(0,1,2)]),
            scenario('empty_node',4,[(0,2,2),(0,2,0),(1,2,0),(1,2,0),(1,2,1)]),
            scenario('all_ties',3,[(0,1,1),(0,2,1),(1,2,1)])]


def scenarios():
    yield from fixtures()
    rng=np.random.default_rng(SEED)
    for t in range(48):
        m=3+t%2
        pairs=np.asarray(list(combinations(range(m),2)))
        if t%4==0:
            es=np.repeat(pairs,int(rng.integers(1,4)) if m==3 else 1,axis=0)
            name=f'random_balanced_{t:02d}'
        else:
            n=int(rng.integers(5,11))
            es=pairs[rng.integers(len(pairs),size=n)]
            name=f'random_asymmetric_{t:02d}'
        labels=rng.choice(3,len(es),p=[.375,.25,.375])
        yield scenario(name,m,np.c_[es,labels])


def enumerate_scores(sc,allowed):
    # Double score gives exact integer states; each row contributes (new-old)*b.
    # Retaining its minimum edit count is sufficient for every at-most-k event.
    zero=(0,)*len(sc.models)
    states={zero:0}
    for r,(i,j,old) in enumerate(zip(sc.i,sc.j,sc.y)):
        nxt={}
        for s,cost in states.items():
            for val in allowed[r]:
                s1=list(s)
                s1[i]+=val-old; s1[j]-=val-old
                key=tuple(s1)
                c=cost+int(val!=old)
                if c<nxt.get(key,np.inf):
                    nxt[key]=c
        states=nxt
    return states


def high_precision_theta(b,s,initial):
    with mp.workdps(65):
        rows=[(int(i),int(j),mp.mpf(n)) for i,j,n in zip(b.i,b.j,b.n) if n]
        scores=[mp.mpf(float(v)) for v in s]
        lam=mp.mpf(b.lam)
        def fun(*t):
            r=[lam*x-y for x,y in zip(t,scores)]
            for i,j,n in rows:
                p=n/(1+mp.exp(t[j]-t[i]))
                r[i]+=p; r[j]-=p
            return tuple(r)
        theta=mp.findroot(fun,tuple(float(v) for v in initial),tol=mp.mpf('1e-111'),maxsteps=50)
        if max(abs(v) for v in fun(*theta)) > mp.mpf('1e-48'):
            raise AssertionError('High-precision independent solve failed')
        return { (u,v):(0 if abs(theta[u]-theta[v])<mp.mpf('1e-45') else int(mp.sign(theta[u]-theta[v])))
                 for u,v in combinations(range(b.m),2) }


def all_refits(aud,scored,pair_ids):
    fits={}
    n_precision=0
    for d in scored:
        s=aud.s+np.asarray(d)*.5
        t=aud.b.fit_independent(s,initial=aud.f.theta)
        gaps={p:t[p[0]]-t[p[1]] for p in pair_ids}
        signs={p:int(np.sign(v)) for p,v in gaps.items()}
        if any(abs(v)<1e-8 for v in gaps.values()):
            signs=high_precision_theta(aud.b,s,t)
            n_precision+=1
        fits[d]=(gaps,signs)
    return fits,n_precision


def exact_greedy(sc,allowed,fits,p,ori):
    """Choose best *exactly refitted* available one-row edit; compare after up to any k."""
    d=(0,)*len(sc.models)
    sizes=[(0,fits[d][0][p]*ori,fits[d][1][p]*ori)]
    available=set(range(len(sc)))
    while available:
        candidates=[]
        for r in sorted(available):
            i,j,old=sc.i[r],sc.j[r],sc.y[r]
            for new in allowed[r]:
                if new==old:
                    continue
                nextd=list(d); nextd[i]+=new-old; nextd[j]-=new-old; nextd=tuple(nextd)
                gap=fits[nextd][0][p]*ori
                candidates.append((gap,r,new,nextd))
        if not candidates:
            break
        # One-shot greedy can stop improving; retain later prefixes anyway and
        # never conflate non-monotonic prefixes with a global guarantee.
        gap,r,_,d=min(candidates)
        available.remove(r)
        sizes.append((len(sizes),gap,fits[d][1][p]*ori))
    return sizes


def first(costs):
    return min(costs, default=None)


def run(out):
    rng=np.random.default_rng(SEED+1)
    cases=[]; budgets=[]; diagnostics=[]; greedy_ledger=[]; schedule_rows=[]
    for sc in scenarios():
        pairs=list(combinations(range(len(sc.models)),2))
        for r,(i,j,y) in enumerate(zip(sc.i,sc.j,sc.y)):
            schedule_rows.append(dict(fixture=sc.name,row=r,model_i=int(i),model_j=int(j),label=int(y)))
        replacement=rng.integers(0,3,len(sc),dtype=np.int8)
        if sc.name=='boundary_no_direct':
            replacement=sc.y.copy()  # impossible under zero discordances
        elif sc.name=='half_swing_only':
            replacement=np.where(sc.y==1,0,1)  # no full swings allowed
        unrestricted_fit_cache=None
        for permission,alt in [('unrestricted',None),('recorded',replacement)]:
            aud=Auditor(sc,alternative=alt)
            perm=[list(range(3)) for _ in sc.y] if alt is None else [sorted(set([a,b])) for a,b in zip(sc.y,alt)]
            states=enumerate_scores(sc,perm)
            if permission=='unrestricted':
                fits,hp=all_refits(aud,states,pairs)
                unrestricted_fit_cache=fits
            else:
                fits=unrestricted_fit_cache
                hp=0
            diagnostics.append(dict(fixture=sc.name,permission=permission,n_rows=len(sc),n_models=aud.b.m,
                                    unique_states=len(states),assignments=int(np.prod([len(p) for p in perm])),high_precision_states=hp,
                                    eligible_rows=aud.pool.eligible,alternatives=None if alt is None else '|'.join(map(str,alt))))
            zero=(0,)*len(sc.models)
            for x,y in pairs:
                key=(x,y); base=fits[zero][1][key]
                case,witnesses,proposals=aud.pair(x,y,extra=True)
                if case['baseline_sign']!=base and not (base==0 and case['baseline_sign'] is None):
                    raise AssertionError('Baseline sign contradicted by independent enumeration')
                case.update(fixture=sc.name,permission=permission,reference_baseline_sign=base)
                if not base:
                    cases.append(case)
                    continue
                u,v=(x,y) if base>0 else (y,x)
                signs=[(cost,fits[d][1][key]*base) for d,cost in states.items()]
                l=first(c for c,s in signs if s==-1)
                nl=first(c for c,s in signs if s<=0)
                tie=first(c for c,s in signs if s==0)
                for w in witnesses:
                    plan=aud.pool.deserialize(w['plan'])
                    r=list(zero)
                    # Independent row-level sign/cost check, expanded before adding scores.
                    for q,new in aud.pool.expand(plan):
                        assert new in perm[q] and new!=sc.y[q]
                        r[sc.i[q]]+=new-sc.y[q]; r[sc.j[q]]-=new-sc.y[q]
                    assert fits[tuple(r)][1][key]*base==w['sign'] and states[tuple(r)]<=w['cost']
                eg=exact_greedy(sc,perm,fits,key,base)
                greedy_radius=first(k for k,g,s in eg if s==-1)
                for k,g,s in eg:
                    greedy_ledger.append(dict(fixture=sc.name,permission=permission,x=x,y=y,k=k,sign=s,gap=g))
                case.update(actual_strict_radius=l,actual_nonstrict_radius=nl,actual_min_tie=tie,exact_greedy_u=greedy_radius)
                if case['balanced']:
                    assert case['oracle_radius']==l and case['oracle_nonstrict']==nl
                for k in range(len(sc)+1):
                    real=l is not None and l<=k
                    nreal=nl is not None and nl<=k
                    ss=decision(k,case['strict_l'],case['strict_u'])
                    ns=decision(k,case['nonstrict_l'],case['nonstrict_u'])
                    assert not ((ss=='certified' and real) or (ss=='witnessed' and not real))
                    assert not ((ns=='certified' and nreal) or (ns=='witnessed' and not nreal))
                    assert not (case['universal_l'] is None or case['universal_l']>k) or not real
                    assert not (case['arithmetic_l'] is None or case['arithmetic_l']>k) or not real
                    assert not (case['arithmetic_sufficient_u'] is not None and k>=case['arithmetic_sufficient_u']) or real
                    checks=dict(fixture=sc.name,permission=permission,x=x,y=y,k=k,strict_possible=real,nonstrict_possible=nreal,
                                strict_status=ss,nonstrict_status=ns,exact_tie_possible=tie is not None and tie<=k,
                                exact_greedy_witness=greedy_radius is not None and greedy_radius<=k)
                    checks.update({m+'_witness':case[m+'_u'] is not None and case[m+'_u']<=k for m in METHODS})
                    budgets.append(checks)
                cases.append(case)
    # Algebraic fixtures: no direct edges, integer tie and impossible under restriction.
    r=[x for x in cases if x['fixture']=='boundary_no_direct' and x['model_x']=='model_0' and x['model_y']=='model_1']
    assert r[0]['actual_strict_radius']==2 and r[0]['actual_min_tie']==1 and r[0]['nonstrict_u']==1
    assert r[1]['strict_impossible'] and r[1]['actual_strict_radius'] is None
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in [('calibration_cases',cases),('calibration_budgets',budgets),('calibration_designs',diagnostics),
                      ('calibration_greedy',greedy_ledger),('calibration_rows',schedule_rows)]:
        pd.DataFrame(rows).to_parquet(out/f'{name}.parquet', index=False,compression='zstd')
    print(f'{len(diagnostics)//2} schedules, {len(cases)} contrast-permission cases, {len(budgets)} baseline-strict integer-budget checks',flush=True)
    return dict(schedules=len(diagnostics)//2,cases=len(cases),case_budget_checks=len(budgets),
                exhaustive_high_precision_states=sum(x['high_precision_states'] for x in diagnostics),
                baseline_strict_cases=sum(x['reference_baseline_sign']!=0 for x in cases),
                balanced_cases=sum(x.get('balanced',False) for x in cases),
                false_strict_certificates=0,false_nonstrict_certificates=0,false_witnesses=0,oracle_discrepancies=0)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',required=True,type=Path); a=p.parse_args()
    t=time.monotonic(); result=run(a.out)
    (a.out/'run.json').write_text(json.dumps(dict(seed=SEED,elapsed_seconds=time.monotonic()-t,**result),indent=2)+'\n')
