#!/usr/bin/env python3
"""Prepare split and roster, validate on train data, or execute atomic dataset/model cells."""
import os
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','BLIS_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[name]='1'
import argparse
from hashlib import sha256
from itertools import product, permutations
import json
import platform
import time
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from study_data import ROOT,DSETS,MODELS,files,load,fit,rng
from games import ExactGame,RealGame,exact,estimate

CAPS=(64,128,256,1024)
METHODS=('kernel','leverage','perm')
R=16
N=320
OUT=ROOT/'results'


def producer():
    h=sha256()
    for p in ['PROTOCOL.md','requirements.txt','code/study_data.py','code/games.py','code/run.py']:
        h.update(p.encode()+b'\0'+(ROOT/p).read_bytes()+b'\0')
    return h.hexdigest()


def paths(d,m):
    return OUT/f'{d}-{m}.npz'


def prep():
    files()
    OUT.mkdir(exist_ok=True)
    memberships=[]; access=[]; plans={}
    for d in DSETS:
        q,y,groups,tr,te,b0,b1,draws,cat=load(d)
        plans[d]={'columns':list(q),'categorical':cat,'background0':q.index[b0].tolist(),
                  'background1':q.index[b1].tolist(),'draws':q.index[draws].tolist()}
        for ids,role,op in [(tr,'train','fit'),(te,'test','score')]:
            frame=pd.DataFrame({'split':d,'parent':'','record_id':[f'{d}:{v}' for v in q.index[ids]],
                    'unit_id':[f'{d}:{v}' for v in q.index[ids]],'group_id':[f'{d}:{v}' for v in groups[ids]],'role':role})
            memberships.append(frame)
            ar=frame[['split','record_id']].copy(); ar['operation']=op; access.append(ar)
        print(d,len(q),len(tr),len(te),len(set(draws)),flush=True)
    pp=pd.concat(memberships,ignore_index=True); pp.to_csv(OUT/'membership.csv',index=False)
    pd.concat(access,ignore_index=True)[['split','operation','record_id']].to_csv(OUT/'planned_access.csv',index=False)
    (OUT/'design.json').write_text(json.dumps(plans,indent=2))
    roster=[dict(panel=f'{d}-{m}',case=str(i),method=a,config=str(cap),seed=str(r),disposition='run')
            for d,m,i,a,cap,r in product(DSETS,MODELS,range(N),METHODS,CAPS,range(R))]
    (OUT/'expected.json').write_text(json.dumps({'fingerprint':producer(),'cells':roster},separators=(',',':')))


def fixture():
    # Independent literal Shapley computation on a known interaction game.
    v=np.array([.1,.15,.20,.25,.10,.15,.2,.49]); p=3
    brute=np.zeros(p)
    for order in permutations(range(p)):
        s=0
        for j in order:
            t=s|(1<<j); brute[j]+=(v[t]-v[s])/6; s=t
    np.testing.assert_allclose(brute,[.13,.18,.08],atol=1e-12)
    np.testing.assert_allclose(exact(v,p),brute,atol=1e-12)


def cell(d,m,pilot):
    wall=time.perf_counter(); cpu=time.process_time()
    if pilot:
        fixture()
    q,y,groups,tr,te,b0,b1,draws,cat=load(d); p=q.shape[1]
    if pilot:
        draws=rng('pilot',d).choice(np.setdiff1d(tr,np.r_[b0,b1]),3,replace=False)
    else:
        design=json.loads((OUT/'design.json').read_text())[d]
        for key,ids in [('draws',draws),('background0',b0),('background1',b1)]:
            assert design[key]==q.index[ids].tolist()
    pipe=fit(q,y,tr,cat,m,d)
    auc=np.nan if pilot else roc_auc_score(y[te],pipe.predict_proba(q.iloc[te])[:,1])
    eg=ExactGame(pipe,q,np.unique(np.r_[draws,b0,b1]),cat,m)
    n=len(draws); reps=2 if pilot else R
    shape=(n,len(METHODS),len(CAPS),reps)
    ref=np.empty((n,p)); alt=ref.copy(); vends=np.empty((n,2)); phis=np.full((*shape,p),np.nan)
    calls=np.zeros(shape,dtype=int); fail=np.full(shape,'',dtype='U80')
    timings=[]; cache={}; total_unique=len(set(draws)); trees_check=[]
    ref_maxerr=0.; method_parity=0.; endpoints_maxerr=0.; warn_bag={}
    for i,k in enumerate(draws):
        if k not in cache:
            v=eg.run(k,b0); w=eg.run(k,b1)
            ref[i]=exact(v,p); alt[i]=exact(w,p); vends[i]=v[[0,-1]]
            np.testing.assert_allclose(ref[i].sum(),v[-1]-v[0],rtol=0,atol=2e-10)
            np.testing.assert_allclose(alt[i].sum(),w[-1]-w[0],rtol=0,atol=2e-10)
            if i<8:
                masks=np.r_[0,len(v)-1,rng('oracle-check',d,m,i).integers(len(v),size=64)]
                for bg,vs in [(b0,v),(b1,w)]:
                    literal=RealGame(pipe,q.iloc[k],q.iloc[bg])(masks)
                    err=float(np.max(np.abs(vs[masks]-literal)))
                    ref_maxerr=max(ref_maxerr,err)
                    np.testing.assert_allclose(vs[masks],literal,rtol=0,atol=2e-10)
                if p<=10:
                    literal=RealGame(pipe,q.iloc[k],q.iloc[b0])(np.arange(len(v)))
                    np.testing.assert_allclose(v,literal,atol=2e-10,rtol=0)
                if m=='rf' and i==0:
                    import shap
                    prep,est=[v for _,v in pipe.steps]
                    zx=prep.transform(q.iloc[[k]]).astype(np.float32)
                    zb=prep.transform(q.iloc[b0]).astype(np.float32)
                    native=shap.TreeExplainer(est,zb,feature_perturbation='interventional')
                    a=native.shap_values(zx,check_additivity=False)[0,:,1]
                    ni=[j for j,name in enumerate(q) if name not in cat]; ci=[q.columns.get_loc(j) for j in cat]
                    trees_check.append(float(np.max(np.abs(a-ref[i,ni+ci]))))
                    np.testing.assert_allclose(a,ref[i,ni+ci],rtol=0,atol=2e-7)
            # Cache duplicated rows only, and evict after final use. This is offline, never in timing.
            if np.any(draws[i+1:]==k):
                cache[k]=(v,ref[i].copy(),alt[i].copy(),vends[i].copy())
        else:
            v,ref[i],alt[i],vends[i]=cache[k]
            if not np.any(draws[i+1:]==k):
                del cache[k]
        for ai,a in enumerate(METHODS):
            for bi,budget in enumerate(CAPS):
                for r in range(reps):
                    j=i,ai,bi,r
                    try:
                        with warnings.catch_warnings(record=True) as caught:
                            warnings.simplefilter('always')
                            aphi, count=estimate(a,budget,p,v.__getitem__,rng('pilot-seed' if pilot else 'explain',d,m,i,a,budget,r))
                        for e in caught:
                            text=str(e.message).split('\n')[0]
                            warn_bag[text]=warn_bag.get(text,0)+1
                        calls[j]=count
                        if not np.isfinite(aphi).all():
                            raise FloatingPointError('nonfinite')
                        if not (2<=count<=budget):
                            raise AssertionError(f'budget {count} > {budget}')
                        err=abs(aphi.sum()-(v[-1]-v[0])); endpoints_maxerr=max(endpoints_maxerr,float(err))
                        if err>1e-9:
                            raise FloatingPointError(f'efficiency {err:.5g}, max|phi| {np.max(np.abs(aphi)):.5g}')
                        phis[j]=aphi
                    except (ValueError,np.linalg.LinAlgError,FloatingPointError) as e:
                        fail[j]=type(e).__name__+':'+str(e)[:60]
                    if (i<8 and r==0):
                        raw=RealGame(pipe,q.iloc[k],q.iloc[b0]); seedkey=('pilot-seed' if pilot else 'explain',d,m,i,a,budget,r)
                        # Each method is warmed by its already completed replay. Ensure predict path is warm, too.
                        raw([0]); raw.calls=0
                        t=time.perf_counter_ns(); tc=time.process_time_ns()
                        real,num=estimate(a,budget,p,raw,rng(*seedkey))
                        ns_cpu=time.process_time_ns()-tc; ns_wall=time.perf_counter_ns()-t
                        assert raw.calls==num==calls[j]
                        if np.isfinite(phis[j]).all():
                            method_parity=max(method_parity,float(np.max(np.abs(real-phis[j]))))
                            np.testing.assert_allclose(real,phis[j],atol=3e-10,rtol=0)
                        timings.append((i,ai,bi,num,ns_cpu,ns_wall))
        if i%32==0 or i+1==n:
            print(f'{d} {m} {i+1}/{n} wall={time.perf_counter()-wall:.2f}',flush=True)
    meta=dict(dataset=d,model=m,features=list(q),rows=len(q),train=len(tr),test=len(te),unique=total_unique,
              train_groups=len(np.unique(groups[tr])),test_groups=len(np.unique(groups[te])),
              test_positive=int(y[te].sum()),auc=None if pilot else float(auc),process_cpu_s=time.process_time()-cpu,
              wall_s=time.perf_counter()-wall,reference_maxerror=ref_maxerr,tree_check=trees_check,
              library_warnings=warn_bag,method_parity_maxerror=method_parity,efficiency_residual=endpoints_maxerr,
              platform=platform.platform(),python=platform.python_version(),fingerprint=producer())
    dest=(OUT/'pilot' if pilot else OUT)/f'{d}-{m}.npz'; dest.parent.mkdir(exist_ok=True,parents=True)
    tmp=dest.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,meta=json.dumps(meta),reference=ref,alternate=alt,phi=phis,calls=calls,fail=fail,
                        endpoints=vends,draw_ids=q.index[draws].to_numpy(),timing=np.array(timings),
                        fit_ids=q.index[tr].to_numpy(),score_ids=np.array([]) if pilot else q.index[te].to_numpy())
    tmp.replace(dest)
    print(json.dumps(meta),flush=True)


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument('action',choices=['prep','pilot','cell','queue']); pa.add_argument('dataset',nargs='?',choices=DSETS)
    pa.add_argument('model',nargs='?',choices=MODELS); a=pa.parse_args()
    if a.action=='prep':
        prep()
    elif a.action=='queue':
        from concurrent.futures import ThreadPoolExecutor
        import subprocess,sys
        def run_one(k):
            d,m=k; p=paths(d,m)
            if p.exists():
                with np.load(p,allow_pickle=False) as z:
                    assert json.loads(str(z['meta']))['fingerprint']==producer() and z['phi'].shape[:4]==(N,3,4,R)
                return
            log=OUT/f'{d}-{m}.log'
            with log.open('a') as f:
                f.write(f'\nLaunch {time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}\n'); f.flush()
                cp=subprocess.run([sys.executable,__file__,'cell',d,m],stdout=f,stderr=subprocess.STDOUT)
                f.write(f'Worker exit code {cp.returncode}\n')
                cp.check_returncode()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(run_one,product(DSETS,MODELS)))
    else:
        if not (a.dataset and a.model): pa.error('provide dataset and model')
        cell(a.dataset,a.model,a.action=='pilot')


if __name__=='__main__':
    main()
