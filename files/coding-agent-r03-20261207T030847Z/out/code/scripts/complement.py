"""Operational whole-catalog complement check, extending the fixed-audit protocol."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from run import BUDGETS, RUN, S, setup, gaussian
from methods import moments, base_corr, shrink, choose
from summarize import group_boot

out=[]
for di,(dataset,ks) in enumerate(BUDGETS.items()):
    for f in range(5):
        roster,_,(fid,_,tid),x,_=setup(dataset,f)
        meta=json.loads((RUN/f'shards/{dataset}-natural-{f}/meta.json').read_text())
        mu,sd,R,n=moments(x[fid]); cov=shrink(base_corr(R,n,20),sd,meta['calibration']['cov_20']['chosen'])
        all_tasks=np.arange(x.shape[1]); rng=np.random.default_rng([S,di,f,505]); rand=[rng.permutation(all_tasks) for _ in range(8)]
        support={}
        for ii in tid:
            visible=np.isfinite(x[ii]); a=tuple(np.flatnonzero(visible))
            if len(a)>max(ks): support.setdefault(a,[]).append(ii)
        for a,ids in support.items():
            a=np.array(a); xx=x[ids]; ob=np.isin(all_tasks,a)
            orders={'trace':[choose(cov,a,all_tasks,max(ks),'trace')], 'entropy':[choose(cov,a,all_tasks,max(ks),'entropy')], 'random':[r[ob[r]] for r in rand]}
            for k in ks:
                for q,ls in orders.items():
                    pred=[]
                    for rr in ls:
                        s=rr[:k]; t=np.setdiff1d(a,s)
                        z,_=gaussian(cov,mu,xx[:,s],s,t)
                        pred.append(100*np.abs(np.clip(z,0,1)-xx[:,t]).mean(axis=1))
                    for i,e in zip(ids,np.mean(pred,axis=0)):
                        out.append((dataset,f,roster.model.iloc[i],roster.group.iloc[i],k,q,len(a)-k,e))
p=Path('results'); p.mkdir(exist_ok=True)
d=pd.DataFrame(out,columns=['dataset','fold','model','group','k','method','targets','mae'])
d.to_csv(RUN/'complement.csv.gz',index=False,compression={'method':'gzip','mtime':0})
ss=[]
for dataset,frame in d.groupby('dataset'):
    gs=sorted(frame.group.unique()); ng=len(gs)
    w=np.random.default_rng(19427).multinomial(ng,np.repeat(1/ng,ng),size=4000).astype(float)
    for k,g in frame.groupby('k'):
        z=g.pivot(index=['group','model'],columns='method',values='mae')[['trace','random','entropy']]
        assert z.notna().all().all()
        b=group_boot(z,w,gs); gap=b[:,1]-b[:,0]; lo,hi=np.quantile(gap,[.025,.975])
        ss.append(dict(dataset=dataset,k=int(k),models=len(z),groups=ng,targets=int(g[g.method=='trace'].targets.sum()),
                       trace=z.trace.mean(),random=z.random.mean(),entropy=z.entropy.mean(),gap=(z.random-z.trace).mean(),lo=lo,hi=hi))
pd.DataFrame(ss).to_csv(p/'complement.csv',index=False)
