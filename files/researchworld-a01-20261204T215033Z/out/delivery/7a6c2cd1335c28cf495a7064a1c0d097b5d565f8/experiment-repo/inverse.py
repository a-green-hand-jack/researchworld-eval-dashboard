#!/usr/bin/env python3
"""Exact inverse cardinal cap frontiers for primary matched entrants."""
import sys
import numpy as np, pandas as pd
from audit import load, scores, ranks, cardinal, Q, INF

def inverse(X,p,rule):
    m=X.shape[1]
    # For each cap compute K once; bisection asks K(cap)<=budget.
    cache={}
    def kcap(cap):
        if cap not in cache: cache[cap]=cardinal(X,p,np.minimum(Q,X[p]+cap),rule)[0]
        return cache[cap]
    out=[]
    for k in range(m+1):
        if kcap(Q)>k: out.append(Q+1); continue
        low,high=0,Q
        while low<high:
            mid=(low+high)//2
            if kcap(mid)<=k:high=mid
            else:low=mid+1
        out.append(low)
    return out

def main(name):
    X,ids,_=load(name); vs=scores(X); R=np.stack([ranks(v) for v in vs],axis=1); cohort=np.flatnonzero((R.min(axis=1)<=20)&(R.min(axis=1)>1)); rec=[]; sums=[]
    for p in cohort:
        a=inverse(X,p,'mean'); b=inverse(X,p,'median')
        for k,(x,y) in enumerate(zip(a,b)):
            rec.append([ids[p],p,k,x,y])
        row={'id':ids[p],'index':p}
        for bound,label in [(200000,'20'),(Q,'100')]:
            for label2,aa,bb in [('mean',a,b),('median',b,a)]:
                witnesses=[(cap,k) for k,(cap,other) in enumerate(zip(aa,bb)) if cap<=bound and cap<other]
                if witnesses:
                    cap,k=min(witnesses); km=cardinal(X,p,np.minimum(Q,X[p]+cap),'mean')[0]; kd=cardinal(X,p,np.minimum(Q,X[p]+cap),'median')[0]
                    row[f'{label2}_cap_{label}']=cap; row[f'{label2}_budget_{label}']=k; row[f'{label2}_Kmean_{label}']=km; row[f'{label2}_Kmedian_{label}']=kd
                else: row[f'{label2}_cap_{label}']=-1
            row[f'reversal_{label}']=row[f'mean_cap_{label}']>=0 and row[f'median_cap_{label}']>=0
        sums.append(row)
    pd.DataFrame(rec,columns=['id','index','budget','mean_cap','median_cap']).to_csv(f'results/{name}_inverse.csv',index=False)
    pd.DataFrame(sums).to_csv(f'results/{name}_reversals.csv',index=False)
    print(name,'n',len(sums),'reversals 20/full',sum(r['reversal_20'] for r in sums),sum(r['reversal_100'] for r in sums),flush=True)
if __name__=='__main__':main(sys.argv[1])
