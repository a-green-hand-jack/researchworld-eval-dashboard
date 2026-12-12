#!/usr/bin/env python3
"""Same-size random supports and deterministic heuristics on all matched targets."""
import sys,itertools,time
import numpy as np,pandas as pd
from scipy.stats import binomtest
from audit import load,scores,replay,Q,INF

def main(name):
 X,ids,_=load(name);n,m=X.shape;B=scores(X)[2];targets=np.flatnonzero(pd.read_csv(f'results/{name}_entrants.csv').matched);primary=pd.read_csv(f'results/{name}_cases.csv');recs=[];t=time.time(); budgets=[1,5,10,20,40,57] if m==57 else [1,2,3,4,6]
 for p in targets:
  x=X[p]; mask=np.arange(n)!=p;o=X[mask]; gap=B[mask]-B[p];rmean=o.sum(axis=1).max();so=np.sort(o,axis=1);rmed=np.max(so[:,(m-1)//2]+so[:,m//2])
  for cap in [20000,50000,100000]:
   u=np.minimum(Q,x+cap); c=(u>o)*2+(u==o)-((x>o)*2+(x==o));g=c.sum(axis=0); A=c[gap>=0]+g;b=gap[gap>=0]
   ks={r:int(primary[(primary['index']==p)&(primary.cap_lattice==cap)&(primary.rule==r)].k.iloc[0]) for r in ['mean','median','borda']}
   for k in budgets:
    if m<=10:
     subsets=list(itertools.combinations(range(m),k));z=np.zeros((len(subsets),m),np.int8)
     for i,s in enumerate(subsets):z[i,list(s)]=1
     exact=True
    else:
     local=np.random.default_rng(20261204+p*100000+cap*100+k);order=np.argsort(local.random((10000,m)),axis=1);z=np.zeros((len(order),m),np.int8);z[np.arange(len(order))[:,None],order[:,:k]]=1;exact=False
    yy=np.sort(x[None,:]+z*(u-x),axis=1)
    wins={'mean':x.sum()+z@(u-x)>rmean,'median':yy[:,(m-1)//2]+yy[:,m//2]>rmed,'borda':np.all(z@A.T>b,axis=1) if len(b) else np.ones(len(z),bool)}
    head=np.argsort(x,kind='stable')[:k].tolist(); gains={'mean':u-x,'median':np.array([np.sort(np.where(np.arange(m)==j,u,x))[(m-1)//2]+np.sort(np.where(np.arange(m)==j,u,x))[m//2] for j in range(m)]),'borda':g}
    for rule in ['mean','median','borda']:
     count=int(wins[rule].sum());total=len(z);ci=(count/total,count/total) if exact else binomtest(count,total).proportion_ci(confidence_level=.95,method='wilson');one=np.argsort(-gains[rule],kind='stable')[:k].tolist()
     recs.append((ids[p],p,cap,k,rule,ks[rule],int(ks[rule]>=0 and ks[rule]<=k),total,count,count/total,ci[0],ci[1],exact,int(replay(X,p,u,rule,head,B)),int(replay(X,p,u,rule,one,B))))
 d=pd.DataFrame(recs,columns=['id','index','cap_lattice','budget','rule','optimal_k','oracle_success','draws','successes','random_success','ci_low','ci_high','exact','headroom_success','one_step_success']);d.to_csv(f'results/{name}_fixed_budget.csv',index=False)
 out=[]
 for (cap,k,rule),a in d.groupby(['cap_lattice','budget','rule']):
  p=a.random_success.to_numpy();se=0 if a.exact.all() else np.sqrt(np.sum(p*(1-p)/a.draws.to_numpy()))/len(a)
  out.append((cap,k,rule,len(a),int(a.oracle_success.sum()),p.mean(),se,int(a.headroom_success.sum()),int(a.one_step_success.sum())))
 pd.DataFrame(out,columns=['cap_lattice','budget','rule','n','oracle_successes','random_mean','random_mc_se','headroom_successes','one_step_successes']).to_csv(f'results/{name}_fixed_budget_summary.csv',index=False);print(name,len(d),'seconds',round(time.time()-t,1),flush=True)
if __name__=='__main__':main(sys.argv[1])
