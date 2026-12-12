#!/usr/bin/env python3
"""Same-budget random and deterministic targeting controls, matched cohort."""
import sys,itertools,time
import numpy as np,pandas as pd
from scipy.stats import binomtest
from audit import load,scores,replay,INF,Q

def main(name):
 X,ids,cols=load(name); n,m=X.shape; B=scores(X)[2]; ent=pd.read_csv(f'results/{name}_entrants.csv'); targets=np.flatnonzero(ent.matched); primary=pd.read_csv(f'results/{name}_cases.csv'); rng=np.random.default_rng(20261204); records=[];t=time.time()
 for p in targets:
  keep=np.arange(n)!=p; o=X[keep]; x=X[p]; rival_mean=o.sum(axis=1).max(); so=np.sort(o,axis=1); rival_med=np.max(so[:,(m-1)//2]+so[:,m//2]); gap=B[keep]-B[p]
  for cap in [20000,50000,100000]:
   u=np.minimum(Q,x+cap); c=(u>o)*2+(u==o)-((x>o)*2+(x==o)); g=c.sum(axis=0); A=c[gap>=0]+g; b=gap[gap>=0]
   ks={r:int(primary[(primary['index']==p)&(primary.cap_lattice==cap)&(primary.rule==r)].k.iloc[0]) for r in ['mean','median','borda']}
   for rule,k in ks.items():
    if k<0 or k>=INF:continue
    if m<=10:
     subsets=list(itertools.combinations(range(m),k)); z=np.zeros((len(subsets),m),dtype=np.int8)
     for i,s in enumerate(subsets):z[i,list(s)]=1
     exact=True
    else:
     # Seeded independent permutations; common sample shared across rules with the same k.
     local=np.random.default_rng(20261204+p*100000+cap*100+k); order=np.argsort(local.random((10000,m)),axis=1); z=np.zeros((len(order),m),np.int8); z[np.arange(len(order))[:,None],order[:,:k]]=1;exact=False
    if rule=='mean': win=(x.sum()+z@(u-x)>rival_mean)
    elif rule=='median':
     y=np.sort(x[None,:]+z*(u-x),axis=1);win=(y[:,(m-1)//2]+y[:,m//2]>rival_med)
    else: win=np.all(z@A.T>b,axis=1) if len(b) else np.ones(len(z),dtype=bool)
    count=int(win.sum()); total=len(win); ci=(count/total,count/total) if exact else binomtest(count,total).proportion_ci(confidence_level=.95,method='wilson')
    head=np.argsort(x,kind='stable')[:k].tolist()
    # One-step rule-specific marginal aggregate gain; stable task index breaks ties.
    if rule=='mean': gain=u-x
    elif rule=='median':
     gain=np.array([np.sort(np.where(np.arange(m)==j,u,x))[(m-1)//2]+np.sort(np.where(np.arange(m)==j,u,x))[m//2] for j in range(m)])
    else:gain=g
    marginal=np.argsort(-gain,kind='stable')[:k].tolist()
    records.append((ids[p],p,cap,rule,k,total,count,count/total,ci[0],ci[1],exact,int(replay(X,p,u,rule,head,B)),int(replay(X,p,u,rule,marginal,B))))
 out=pd.DataFrame(records,columns=['id','index','cap_lattice','rule','optimal_k','draws','successes','random_success','ci_low','ci_high','exact','headroom_success','one_step_success']);out.to_csv(f'results/{name}_targeting.csv',index=False); print(name,len(out),'seconds',round(time.time()-t,1),flush=True)
if __name__=='__main__':main(sys.argv[1])
