"""Finite-ensemble randomized graph clustering comparator (1-hop-max)."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.special import logsumexp

from study.graphs import graph, support
from study.sim import (BETA, SIGMA, cases, rng, signal, features, bases,
                       exposure_weights, svd_fit, conditional, snipe, N_MAIN)

POOL_SIZE = 32


def hopmax(a, seed):
    """Uniformly ordered seeds; each vertex chooses the highest-ranked closed neighbor."""
    rank = rng(6,seed).permutation(a.shape[0])
    best = np.maximum(rank,np.maximum.reduceat(rank[a.indices],a.indptr[:-1]))
    return np.unique(best,return_inverse=True)[1]


def one(args):
    (kind,nn,dd,gi), data = args
    start = time.perf_counter()
    gid = ['regular','ba','ws','sbm','diffuse','snap','stanford'].index(kind)
    gs = int(rng(0,gid,nn,dd,gi).integers(2**30))
    g,a = graph(kind,nn,dd,gs,data)
    d = np.asarray(a.sum(axis=1)); n=len(d)
    x = rng(2,gs).standard_normal(n)
    wx = (a@x)/d
    v = np.tanh(np.log(d/d.mean())); v -= v.mean()
    zeros, ones = np.zeros(n),np.ones(n)
    c = (features(ones,ones,ones,x,wx,v)-features(zeros,zeros,zeros,x,wx,v)).mean(axis=0)
    bb = bases(v,False)
    groups, supports, effective, ns, cuts = [],[],[],[],[]
    ix = a.nonzero()[0]
    for j in range(POOL_SIZE):
        cl = hopmax(a,int(rng(7,gs,j).integers(2**30)))
        groups.append(cl)
        supports.append(support(a,cl))
        size = np.bincount(cl)
        effective.append(n**2/(size@size)); ns.append(len(size)); cuts.append(np.mean(cl[ix]!=cl[a.indices]))
    pu, ru = (np.mean([sp[j] for sp in supports],axis=0) for j in (2,3))
    key=dict(kind=kind,n_target=nn,d_target=dd,n=n,graph_index=gi,graph_seed=gs,design='ensemble')
    stats=dict(key,partitions=POOL_SIZE,mean_clusters=np.mean(ns),mean_effective_clusters=np.mean(effective),
               mean_cut=np.mean(cuts),e_full=2*pu.sum(),e_relaxed=2*ru.sum(),
               log10_ht_noise_floor=(np.log(2*SIGMA**2)-2*np.log(n)+logsumexp(-np.log(pu)))/np.log(10))
    rows,sup=[],[]
    for rep in range(N_MAIN):
        rg = rng(8,gs,rep)
        j = rg.integers(POOL_SIZE)
        cl = groups[j]
        B,k,p,rp,_ = supports[j]
        bits = rg.integers(0,2,cl.max()+1).astype(float)
        z = bits[cl]; s=(a@z)/d; r=(a@s)/d
        fp,fm = (z==1)&(s==1),(z==0)&(s==0)
        rp_obs,rm_obs = (z==1)&(s>=.75),(z==0)&(s<=.25)
        sup.append(dict(key,rep=rep,partition=j,full_plus=fp.sum(),full_minus=fm.sum(),
                        relaxed_plus=rp_obs.sum(),relaxed_minus=rm_obs.sum(),tail_count=(s>.8).sum()))
        fixed={}
        fixed['ht'],fixed['hajek'] = exposure_weights(pu,fp,fm)
        fixed['ht_cond'],fixed['hajek_cond'] = exposure_weights(p,fp,fm)
        fixed['ht75'],fixed['hajek75'] = exposure_weights(ru,rp_obs,rm_obs)
        fixed['ht75_cond'],fixed['hajek75_cond'] = exposure_weights(rp,rp_obs,rm_obs)
        fixed['snipe1'],fixed['snipe3'] = (w/n for w in snipe(k,B@bits))
        dp,dm=z==1,z==0
        fixed['dim']=dp/dp.sum()-dm/dm.sum() if dp.any() and dm.any() else None
        X=features(z,s,r,x,wx,v)
        for name in ('linear','cubic','rich1','tail_oracle'):
            cols=bb[name]; fit=svd_fit(X[:,cols],c[cols]); fixed[name]=None if fit is None else fit[2]
        eps = rng(4,gs,rep).standard_normal(n)
        f=signal(z,s,r,v)
        for mech in ('linear','cubic','tail'):
            mu=.4*x+.3*wx+BETA*z+.8*f[mech]; tau=BETA+.8
            for name,w in fixed.items():
                bias,cvar,est = np.nan,np.nan,np.nan
                if w is not None:
                    bias,cvar = conditional(w,mu,tau,cl,0.)
                    est = w@(mu+SIGMA*eps)
                rows.append(dict(key,rep=rep,mech=mech,method=name,gamma=.8,rho=0.,tau=tau,
                                 estimate=est,cbias=bias,cvar=cvar))
    print(f'ensemble/{kind}-{dd}: {time.perf_counter()-start:.1f}s',flush=True)
    return rows,sup,stats


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--data',default='data')
    cli.add_argument('--output',required=True)
    cli.add_argument('--workers',type=int,default=1)
    ns=cli.parse_args()
    output=Path(ns.output); output.mkdir(exist_ok=True,parents=True)
    start=time.perf_counter()
    with ProcessPoolExecutor(max_workers=ns.workers) as pool:
        res=list(pool.map(one,[(s,ns.data) for s in cases('flex')]))
    for j,filename in enumerate(('cases.parquet','support.parquet','graphs.parquet')):
        records = [r for item in res for r in (item[j] if j<2 else [item[j]])]
        pd.DataFrame(records).to_parquet(output/filename,index=False,compression='zstd')
    (output/'runtime.txt').write_text(f'Workers: {ns.workers}\nElapsed seconds: {time.perf_counter()-start:.2f}\n')


if __name__=='__main__':
    main()
