#!/usr/bin/env python3
"""Seeded, restartable replay on the fixed archive. Run via reproduce.sh."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import hashlib
import json
from pathlib import Path
import resource
import time

import joblib
import numpy as np
from acquire import verify
from methods import draw, weights, strata_of, irt_predict, fit_panels

ROOT=Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/'research/plan.json').read_text())
METHODS=PLAN['methods'] + [f'{k}_{a}' for a in PLAN['ridge_sensitivity']
                          for k in ('aipw','jack','strat_aipw','strat_jack')]
BUDGETS=PLAN['budgets']

def fingerprint():
    return hashlib.sha256(b''.join(p.read_bytes() for p in [ROOT/'research'/f for f in ('plan.json','data.sha256')]+sorted((ROOT/'code').glob('*.py')) if p.name in {'methods.py','run.py','plan.json','data.sha256'})).hexdigest()


def rng(*keys):
    return np.random.default_rng(np.random.SeedSequence([PLAN['master'],*keys]))


def load(name):
    xx=joblib.load(ROOT/'data'/f'{name}.jbl')
    assert xx.ndim==2 and ((xx==0)|(xx==1)).all()
    namespaces=None
    if PLAN['benchmarks'][name]=='open':
        names=joblib.load(ROOT/'data'/f'{name}_models.jbl')
        assert len(names)==len(xx)
        first={}
        for j,n in enumerate(names):
            if n in first:
                assert np.array_equal(xx[j],xx[first[n]])
            else:
                first[n]=j
        raw=np.array(list(first.values()))
        namespaces=np.array([n.split('/')[0].lower() for n in first])
    else:
        raw=np.arange(len(xx))  # no authenticated benchmark-specific names
    return xx[raw].astype(float), raw, namespaces


def cohort(x, org, bi, regime, rep):
    n=len(x)
    k=int(np.ceil(n*PLAN['target_fraction']))
    r=rng(11,bi,rep)
    if regime=='row':
        target=np.sort(r.choice(n,k,replace=False))
    elif regime=='organization':
        u,inv=np.unique(org,return_inverse=True)
        counts=np.bincount(inv)
        for _ in range(10_000):
            perm=r.permutation(len(u))
            j=np.searchsorted(counts[perm].cumsum(),k)+1
            target=np.flatnonzero(np.isin(inv,perm[:j]))
            if len(target)<=n//2:
                break
        else:
            raise ValueError('no valid organization split')
        assert not set(org[target]) & set(org[np.setdiff1d(np.arange(n),target)])
    elif regime=='frontier':
        # This allocation is deliberately outcome-defined. No threshold or target
        # label is passed to the methods; all score ties go to the same side.
        counts=x.sum(axis=1)
        thresh=np.sort(counts)[n-k]
        target=np.flatnonzero(counts>=thresh)
    else:
        raise ValueError(regime)
    source=np.setdiff1d(np.arange(n),target)
    assert len(source)>=16 and len(target)>=12
    return source,target


def expected(name):
    return [r for r in PLAN['regimes'] if r!='organization' or PLAN['benchmarks'][name]=='open']


def checked(p,nrep):
    with np.load(p,allow_pickle=False) as z:
        assert z['lock'].item()==fingerprint()
        assert z['m'].tolist()==METHODS and z['budgets'].tolist()==BUDGETS
        assert (z['nrep']==nrep).all()
        for r in z['regimes'].tolist():
            for j in range(nrep):
                q=f'{r}_{j}_'
                nt=len(z[q+'target'])
                assert z[q+'pred'].shape==(len(BUDGETS),len(METHODS),nt)
                assert np.isfinite(z[q+'pred']).all() and len(z[q+'truth_counts'])==nt
    return True


def run(name, out, nrep, resume=False):
    start, cpu=time.perf_counter(),time.process_time()
    out.mkdir(parents=True,exist_ok=True)
    dest=out/f'{name}.npz'
    if dest.exists() and resume:
        try:
            if checked(dest,nrep): return (name,'reused')
        except (ValueError, AssertionError, KeyError, OSError):
            pass
    bi=list(PLAN['benchmarks']).index(name)
    x, raw, org=load(name)
    N=x.shape[1]
    records=dict(lock=fingerprint(),nrep=nrep,regimes=expected(name),m=METHODS,budgets=BUDGETS,
                 raw=raw,N=N)
    allfits=0
    for regime in expected(name):
        ri=PLAN['regimes'].index(regime)
        for rep in range(nrep):
            src,destrows=cohort(x,org,bi,regime,rep)
            k=f'{regime}_{rep}_'
            f=time.perf_counter()
            if rep==0 or regime!='frontier':
                xx=x[src].copy()
                irt, panels=fit_panels(xx,BUDGETS,int(rng(29,bi,ri,rep).integers(2**31)))
                h=strata_of(xx,PLAN['strata'])
                allfits+=time.perf_counter()-f
            # A common set of item priorities pairs methods and nests budgets.
            # It is independent of source fitting and randomized separately by replay block.
            p=rng(47,bi,ri,rep).random(N)
            preds=[]; masks=[]; bs=[]
            for b in BUDGETS:
                sa,wa,rr,ro,si,wi,blend=panels[b]
                answers=lambda s: x[np.ix_(destrows,s)]
                ret={}
                for group,prefix in [([np.arange(N)],''),(h,'strat_')]:
                    d=draw(group,p,b)
                    si_d=np.concatenate(d)
                    y=answers(si_d)
                    masks.extend([si_d])
                    w,off=weights(xx,group,d,PLAN['alpha'])
                    yh=w@y.T+off[:,None]
                    for m,pr in zip(('mean','diff','aipw','jack','rand_ridge'),yh):
                        ret[prefix+m]=pr
                    for a in PLAN['ridge_sensitivity']:
                        w,off=weights(xx,group,d,a)
                        yh=w[2:4]@y.T+off[2:4,None]
                        ret[f'{prefix}aipw_{a}'],ret[f'{prefix}jack_{a}']=yh
                z=answers(sa)
                ret['anchor']=z@wa
                ret['anchor_ridge']=z@rr+ro
                z=answers(si)
                ret['irt']=irt_predict(irt,si,z)
                ret['gp_irt']=blend*(z@wi)+(1-blend)*ret['irt']
                preds.append(np.stack([ret[a] for a in METHODS]))
                masks.extend([sa,si]); bs.append(blend)
            records[k+'source']=src
            records[k+'target']=destrows
            records[k+'pred']=np.stack(preds)
            records[k+'queries']=np.concatenate(masks)  # 4 panels per budget; order uniform, strat, anchor, IRT
            records[k+'blend']=np.array(bs)
            # Scoring route only: full row accessed after all prediction arrays are fixed.
            records[k+'truth_counts']=x[destrows].sum(axis=1).astype(np.int64)
    tmp=out/f'{name}.tmp.npz'
    np.savez_compressed(tmp,**records)
    checked(tmp,nrep)
    tmp.replace(dest)
    receipt=dict(dataset=name, lock=fingerprint(), sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
                 wall_seconds=time.perf_counter()-start, fit_seconds=allfits,
                 cpu_seconds=time.process_time()-cpu, max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 completed=nrep*len(expected(name)), status='committed')
    rpt=out/f'{name}.receipt.tmp'
    rpt.write_text(json.dumps(receipt,indent=2)+'\n')
    rpt.replace(out/f'{name}.receipt.json')
    return receipt


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--out',type=Path,default=ROOT/'results/raw')
    args.add_argument('--datasets',nargs='+',choices=list(PLAN['benchmarks']),default=list(PLAN['benchmarks']))
    args.add_argument('--jobs',type=int,default=4)
    args.add_argument('--reps',type=int,default=PLAN['seeds'])
    args.add_argument('--resume',action='store_true')
    a=args.parse_args()
    verify()
    start=time.perf_counter()
    with ProcessPoolExecutor(a.jobs) as p:
        for report in p.map(partial(run,out=a.out,nrep=a.reps,resume=a.resume), a.datasets):
            print(json.dumps(report),flush=True)
    print(f'wall_seconds_total {time.perf_counter()-start:.3f}',flush=True)
