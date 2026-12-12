#!/usr/bin/env python3
"""Exact fixed-point endpoint audit; see README for estimand and provenance."""
import json, itertools, sys, time
import numpy as np, pandas as pd
from scipy.stats import rankdata
from scipy.optimize import milp, Bounds, LinearConstraint

Q=1_000_000
INF=999
CAPS=[0,10000,20000,50000,100000,200000,300000,500000,1000000]

def load(name):
    if name=='helm':
        j=json.load(open('data/helm.json')); rows=j['rows']; columns=[h['value'] for h in j['header'][2:]]
        X=np.array([[c.get('value',np.nan) for c in r[2:]] for r in rows],float)
        keep=np.isfinite(X).all(axis=1); X=X[keep]; rows=[r for r,k in zip(rows,keep) if k]
        ids=[r[0]['value']+' | '+r[2]['run_spec_names'][0].split('model=')[1].split(',')[0] for r in rows]
        official=np.array([r[1]['value'] for r in rows]); err=np.max(abs(official-X.mean(axis=1)))
    else:
        d=pd.read_parquet('data/openllm.parquet'); columns=['IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO']
        X=d[columns].to_numpy(float)/100; keep=np.isfinite(X).all(axis=1); X=X[keep]; d=d.loc[keep]
        ids=d.eval_name.tolist(); err=np.max(abs(d['Average ⬆️'].to_numpy()/100-X.mean(axis=1)))
    assert np.min(X)>=0 and np.max(X)<=1 and len(set(ids))==len(ids)
    print(name,'shape',X.shape,'aggregate max error',err,flush=True)
    return np.rint(X*Q).astype(np.int64),ids,columns

def scores(X):
    n,m=X.shape
    mean=X.sum(axis=1); s=np.sort(X,axis=1); med=s[:,(m-1)//2]+s[:,m//2]
    borda=np.sum(np.column_stack([(2*rankdata(X[:,j],method='average')).astype(np.int64) for j in range(m)]),axis=1)
    return mean,med,borda

def ranks(v): return rankdata(-v,method='min').astype(np.int64) # descending competition rank

def cardinal(X,p,u,rule,strict=True):
    n,m=X.shape; x=X[p]; others=np.arange(n)!=p
    if rule=='mean':
        gap=X.sum(axis=1)[others].max()-x.sum()
        if gap<0 or (not strict and gap==0):return 0,[]
        order=np.argsort(-(u-x),kind='stable'); v=np.cumsum((u-x)[order]); hits=np.flatnonzero(v>gap if strict else v>=gap)
        return (int(hits[0]+1),order[:hits[0]+1].tolist()) if len(hits) else (INF,[])
    ss=np.sort(X,axis=1); rival=(ss[:,(m-1)//2]+ss[:,m//2])[others].max()
    if x is None: raise AssertionError
    base=np.sort(x)[(m-1)//2]+np.sort(x)[m//2]
    if base>rival or (not strict and base==rival):return 0,[]
    if m%2:
        good=(2*x>rival) if strict else (2*x>=rival)
        eligible=(2*u>rival) if strict else (2*u>=rival)
        need=(m+1)//2-int(np.sum(good)); cand=np.flatnonzero((~good)&eligible)
        return (need,cand[:need].tolist()) if len(cand)>=need else (INF,[])
    # Enumerate the attainable lower central order statistic and cover two nested thresholds.
    h=m//2; best=INF; witness=[]
    for a in np.unique(np.r_[x,u]):
        low0=x>=a; low1=u>=a
        high0=low0 & ((x>rival-a) if strict else (x>=rival-a))
        high1=low1 & ((u>rival-a) if strict else (u>=rival-a))
        dl=max(0,h+1-int(low0.sum())); dh=max(0,h-int(high0.sum()))
        l=(low1.astype(int)-low0.astype(int)); r=(high1.astype(int)-high0.astype(int))
        both=np.flatnonzero((l==1)&(r==1)).tolist(); onlyl=np.flatnonzero((l==1)&(r==0)).tolist(); onlyh=np.flatnonzero((l==0)&(r==1)).tolist()
        take=min(len(both),max(dl,dh)); sub=both[:take]; sub+=onlyl[:max(0,dl-take)]; sub+=onlyh[:max(0,dh-take)]
        if len(sub)<best and len(sub)>=max(dl,dh,dl+dh-len(both)) and take+len(onlyl)>=dl and take+len(onlyh)>=dh:
            best=len(sub); witness=sub
    return best,witness

def borda(X,p,u,B,strict=True):
    n,m=X.shape; x=X[p]; keep=np.arange(n)!=p; others=X[keep]; gap=B[keep]-B[p]
    if gap.max()<0 or (not strict and gap.max()==0):return 0,[],0,0,'already'
    # doubled pairwise credit changes, each entry 0,1,2
    c=((u[None,:]>others).astype(np.int8)*2+(u[None,:]==others).astype(np.int8)-((x[None,:]>others).astype(np.int8)*2+(x[None,:]==others).astype(np.int8)))
    g=c.sum(axis=0); active=gap>=0 if strict else gap>0; A=(c[active]+g).astype(np.float64); b=gap[active]+int(strict)
    if np.any(A.sum(axis=1)<b):return INF,[],INF,INF,'all-cap-impossible'
    sortedA=np.sort(A,axis=1)[:,::-1]; lower=int(np.max(np.argmax(np.cumsum(sortedA,axis=1)>=b[:,None],axis=1)+1))
    target=int(gap.max()+int(strict)); gs=np.sort(g)[::-1].cumsum(); upper=int(np.argmax(gs>=target)+1) if gs[-1]>=target else INF
    # single constraint's highest-gain task list often realizes the joint lower bound
    for row in A:
        order=np.argsort(-row,kind='stable')[:lower]
        if np.all(A[:,order].sum(axis=1)>=b):return lower,order.tolist(),lower,upper,'lower-bound-witness'
    if m<=10:
        for k in range(lower,m+1):
            for sub in itertools.combinations(range(m),k):
                if np.all(A[:,sub].sum(axis=1)>=b):return k,list(sub),lower,upper,'exhaustive'
        raise AssertionError('all cap check')
    res=milp(np.ones(m),integrality=np.ones(m),bounds=Bounds(0,1),constraints=LinearConstraint(A,b,np.inf),options={'time_limit':120})
    if res.status!=0:return -1,[],lower,upper,'solver-'+str(res.status)
    sub=np.flatnonzero(res.x>0.5).tolist(); assert np.all(A[:,sub].sum(axis=1)>=b)
    return len(sub),sub,lower,upper,'milp-optimal'

def replay(X,p,u,rule,sub,B,strict=True):
    y=X[p].copy(); y[sub]=u[sub]
    keep=np.arange(len(X))!=p
    if rule=='mean':
        a=y.sum(); b=X[keep].sum(axis=1).max(); return bool(a>b if strict else a>=b)
    if rule=='median':
        m=X.shape[1]; sy=np.sort(y); so=np.sort(X[keep],axis=1)
        a=sy[(m-1)//2]+sy[m//2]; b=np.max(so[:,(m-1)//2]+so[:,m//2]); return bool(a>b if strict else a>=b)
    # Independently compute post-change target and rival pairwise credits.
    o=X[keep]; old=((X[p]>o)*2+(X[p]==o)).astype(int); new=((y>o)*2+(y==o)).astype(int)
    delta=(new-old).sum(axis=1)
    return bool(np.all(B[p]+delta.sum()>B[keep]-delta if strict else B[p]+delta.sum()>=B[keep]-delta))

def main(name):
    X,ids,cols=load(name); n,m=X.shape; M,D,B=scores(X); R=np.stack([ranks(v) for v in (M,D,B)],axis=1)
    matched=(R.min(axis=1)<=20)&(R.min(axis=1)>1)
    pd.DataFrame({'id':ids,'mean_rank':R[:,0],'median_rank':R[:,1],'borda_rank':R[:,2],'matched':matched}).to_csv(f'results/{name}_entrants.csv',index=False)
    records=[]; start=time.time()
    for p in range(n):
        for cap in CAPS:
            u=np.minimum(Q,X[p]+cap)
            for rule in ['mean','median','borda']:
                if rule=='borda': k,sub,lo,hi,status=borda(X,p,u,B)
                else: k,sub=cardinal(X,p,u,rule); lo=hi=k; status='exact'
                if k<INF and k>=0:
                    assert len(sub)==k and replay(X,p,u,rule,sub,B), (name,p,cap,rule,k,sub)
                records.append((ids[p],p,cap,rule,k,lo,hi,status,','.join(map(str,sub))))
        if p%100==0: print(name,p,'/',n,'seconds',round(time.time()-start,1),flush=True)
        if p%100==0 or p==n-1:
            pd.DataFrame(records,columns=['id','index','cap_lattice','rule','k','lower','upper','status','support_indices']).to_csv(f'results/{name}_cases.csv',index=False)
    print(name,'finished',time.time()-start,flush=True)

if __name__=='__main__':main(sys.argv[1])
