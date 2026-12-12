"""Uniform-support comparison, exact at d=6, paired Monte Carlo at d=57."""
import argparse
from hashlib import sha256
from pathlib import Path

from numba import njit
import numpy as np
import pandas as pd

from census import targets, BUDGET_PP, bounds, passes
from inputs import parse_helm,parse_hf,check_sources
from solver import TOL,frontier,batch_cost

SEED=6073931
DRAWS=2048


@njit(cache=True)
def subset_counts_exact(x,a,t,bs):
    d=len(x)
    hit=np.zeros((d+1,len(bs),4),np.int64)
    n=np.zeros(d+1,np.int64)
    editable=np.flatnonzero(a>TOL)
    for subset in range(1<<len(editable)):
        cap=np.zeros(d)
        ks=0
        for j,i in enumerate(editable):
            if (subset>>j)&1:
                cap[i]=a[i]
                ks+=1
        f0=frontier(x,cap,t[0],0)[0][-1]
        f1=frontier(x,cap,t[1],1)[0][-1]
        for k in range(ks,d+1 if ks==len(editable) else ks+1):
            n[k]+=1
            for j,B in enumerate(bs):
                z=(np.isfinite(f0) and f0<=B+TOL)+2*(np.isfinite(f1) and f1<=B+TOL)
                hit[k,j,z]+=1
    return hit,n


@njit(cache=True)
def prefixes_odd(x,a,t,bs,permutations):
    # For each order of the eligible tasks, compute fixed-prefix mean and odd median
    # by total capacity and the r cheapest eligible crossings, respectively.
    d=len(x)
    assert d%2==1
    hit=np.zeros((d+1,len(bs),4),np.int64)
    need=max(0.,(t[0]-np.mean(x))*d) if t[0]<=1+TOL else np.inf
    g=t[1]-x
    quota=max(0,d//2+1-np.sum(g<=TOL))
    cheap=np.zeros(quota)
    for order in permutations:
        amount=total=0.
        l=0
        for k in range(d+1):
            if 0<k<=len(order):
                i=order[k-1]
                amount+=a[i]
                cost=g[i]
                if quota and cost>TOL and cost<=a[i]+TOL:
                    cost=min(cost,a[i]); j=min(l,quota-1)
                    if l<quota:
                        total+=cost; l+=1
                    elif cost<cheap[j]:
                        total+=cost-cheap[j]
                    else:
                        j=-1
                    if j>=0:
                        while j>0 and cheap[j-1]>cost:
                            cheap[j]=cheap[j-1]; j-=1
                        cheap[j]=cost
            f0=need if np.isfinite(need) and (need-amount)/d<=TOL else np.inf
            f1=total if l==quota else np.inf
            for j,B in enumerate(bs):
                z=(np.isfinite(f0) and f0<=B+TOL)+2*(np.isfinite(f1) and f1<=B+TOL)
                hit[k,j,z]+=1
    return hit,np.full(d+1,len(permutations))


def stats(h, n, o, exact):
    # h[n_target,k,budget,state], ns[n_target,k], o[n_target,k,budget,rule]
    p=h/n[:,:,None,None]
    p0=p[...,1]+p[...,3]; p1=p[...,2]+p[...,3]
    denom=np.where(exact, np.inf, n[:,:,None]-1)
    var0=p0*(1-p0)/denom; var1=p1*(1-p1)/denom
    vard=(p[...,1]+p[...,2]-(p1-p0)**2)/denom
    return p,p0,p1, var0,var1,np.maximum(vard,0.)


def run(board,out):
    x=board.x; n,d=x.shape
    s,t,leaders,rank=targets(x)
    t=t[:,:2]
    keep=~leaders[:,:2].any(axis=1)
    ind=np.flatnonzero(keep); x=x[keep]; t=t[keep]
    n,d=x.shape
    near=rank[keep] <= (len(board.ids)+9)//10
    ids=np.asarray(board.ids)[keep]
    bb=d*np.array(BUDGET_PP)/100
    # Same ordering draws across absolute caps (positive-capacity tasks are identical).
    counts=[]; summary=[]
    for c in (.1,1.):
        a=bounds(x,c)
        oracle=batch_cost(x,a,t,np.array([0,1]))
        o=np.stack([passes(oracle,d,bp) for bp in BUDGET_PP],axis=-1).transpose(0,2,3,1)
        h=np.empty((n,d+1,len(bb),4),np.int64); ns=np.empty((n,d+1),np.int64); positive=(a>TOL).sum(1)
        for i in range(n):
            if d<=6:
                h[i],ns[i]=subset_counts_exact(x[i],a[i],t[i],bb)
            else:
                token=sha256(f'{SEED}/{board.name}/{ids[i]}'.encode()).digest()[:8]
                rng=np.random.default_rng(int.from_bytes(token,'little'))
                cand=np.flatnonzero(a[i]>TOL)
                rr=np.array([rng.permutation(cand) for _ in range(DRAWS)])
                h[i],ns[i]=prefixes_odd(x[i],a[i],t[i],bb,rr)
        assert (h.sum(-1)==ns[:,:,None]).all()
        assert (((h[...,1]+h[...,3])==0)|o[...,0]).all()
        assert (((h[...,2]+h[...,3])==0)|o[...,1]).all()
        assert np.array_equal(h[:,0,:,3]==ns[:,0,None],o[:,0].all(-1))
        assert np.array_equal(h[:,-1,:,3]==ns[:,-1,None],o[:,-1].all(-1))
        exact=(d<=6)|((np.arange(d+1)[None,:,None]==0)|(np.arange(d+1)[None,:,None]>=positive[:,None,None])|~o.any(-1))
        assert (h[:,-1,:,1]+h[:,-1,:,3]==o[:,-1,:,0]*ns[:,-1,None]).all()
        assert (h[:,-1,:,2]+h[:,-1,:,3]==o[:,-1,:,1]*ns[:,-1,None]).all()
        p,p0,p1,v0,v1,vd=stats(h,ns,o,exact)
        bidx=np.tile(np.array(BUDGET_PP),(d+1)*n)
        counts.append(pd.DataFrame(dict(board=board.name,cap=c,d=d,id=np.repeat(ids,(d+1)*len(bb)),
            k=np.tile(np.repeat(np.arange(d+1),len(bb)),n),budget_avg_pp=bidx, near=np.repeat(near,(d+1)*len(bb)),
            n_support=np.broadcast_to(ns[:,:,None],h.shape[:-1]).ravel(), exact=np.broadcast_to(exact,h.shape[:-1]).ravel(),
            neither=h[...,0].ravel(),mean_only=h[...,1].ravel(),median_only=h[...,2].ravel(),both=h[...,3].ravel(),
            oracle_mean=o[...,0].ravel(),oracle_median=o[...,1].ravel())))
        for cohort,m in [('all',np.ones(n,bool)),('near',near)]:
            size=int(m.sum())
            for k in range(d+1):
                for j,bp in enumerate(BUDGET_PP):
                    sli=(m,k,j)
                    nex=int(np.broadcast_to(exact,h.shape[:-1])[sli].sum())
                    a0,a1=o[sli].mean(0)
                    u0,u1=p0[sli].mean(),p1[sli].mean()
                    eps_hoeffding=np.sqrt(2*np.log(2/.05)*(size-nex)/DRAWS)/size
                    summary.append(dict(board=board.name,cohort=cohort,cap=c,d=d,k=k,budget_avg_pp=bp,n=size,n_exact=nex,
                        oracle_mean=a0,oracle_median=a1,uniform_mean=u0,uniform_median=u1,
                        oracle_minus_uniform_mean=a0-u0,oracle_minus_uniform_median=a1-u1,
                        uniform_median_minus_mean=u1-u0,uniform_both=p[sli][:,3].mean(),
                        se_mean=np.sqrt(v0[sli].sum())/size,se_median=np.sqrt(v1[sli].sum())/size,
                        se_median_minus_mean=np.sqrt(vd[sli].sum())/size,
                        hoeffding95_halfwidth_median_minus_mean=eps_hoeffding,
                        hoeffding95_halfwidth_marginal=eps_hoeffding/2))
    out.mkdir(exist_ok=True,parents=True)
    pd.concat(counts,ignore_index=True).to_parquet(out/f'{board.name}_supports.parquet',index=False)
    pd.DataFrame(summary).to_csv(out/f'{board.name}_targeting.csv',index=False)
    print(board.name,'targeting completed',flush=True)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); check_sources(a.data)
    for b in (parse_helm(a.data),parse_hf(a.data)):
        run(b,a.out)


if __name__=='__main__':
    main()
