#!/usr/bin/env python3
"""Validate trial records, aggregate equal-model/equal-task replay metrics and paired effects."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, rankdata, t
from run import PLAN, METHODS, BUDGETS, ROOT, expected, load, fingerprint, cohort, rng

METRICS=['mae','rmse','bias','rho','tau','close_error','range_out']
PAIRS=[('aipw','jack'),('strat_aipw','strat_jack'),('mean','jack'),('diff','jack'),
       ('mean','strat_mean'),('diff','strat_diff'),('jack','strat_jack'),('strat_diff','strat_jack'),
       ('rand_ridge','strat_jack'),('anchor','anchor_ridge'),('aipw','strat_jack'),('irt','gp_irt'),
       ('aipw_1','jack_1'),('aipw_100','jack_100'),('strat_aipw_1','strat_jack_1'),
       ('strat_aipw_100','strat_jack_100')]

def evaluate(pred, c, N):
    y=c/N
    d=pred-y[None,:]
    # True ties are exact integer correct counts; numerical prediction ties at 1e-12.
    rp=np.round(pred,12)
    ry=rankdata(c)
    r=rankdata(rp,axis=1)
    r-=r.mean(axis=1,keepdims=True)
    ry-=ry.mean()
    den=np.linalg.norm(r,axis=1)*np.linalg.norm(ry)
    rho=np.divide(r@ry,den,out=np.zeros(len(r)),where=den>0)
    tau=np.array([kendalltau(row,c,variant='b').statistic if p else 0. for row,p in zip(rp,den)])
    i,j=np.where((c[:,None]>c[None,:]) & (100*(c[:,None]-c[None,:])<=2*N))
    q=rp[:,i]-rp[:,j]
    bad=((q<0)+.5*(q==0)).mean(axis=1) if len(i) else np.full(len(pred),np.nan)
    return np.c_[abs(d).mean(axis=1)*100,(d**2).mean(axis=1)**.5*100,d.mean(axis=1)*100,
                 rho,tau,bad*100,((pred<-1e-12)|(pred>1+1e-12)).mean(axis=1)*100],len(i),den==0


def analyze(raw,out):
    out.mkdir(parents=True,exist_ok=True)
    rows, inv, calibration, support = [], [], [], []
    nrep=PLAN['seeds']
    assert {x.stem for x in raw.glob('*.npz')}==set(PLAN['benchmarks'])
    for bi,(d,source) in enumerate(PLAN['benchmarks'].items()):
        p=raw/f'{d}.npz'
        rec=json.loads((raw/f'{d}.receipt.json').read_text())
        assert rec['lock']==fingerprint() and rec['sha256']==hashlib.sha256(p.read_bytes()).hexdigest()
        assert rec['status']=='committed' and rec['completed']==nrep*len(expected(d))
        x, rawids, org=load(d)
        with np.load(p,allow_pickle=False) as z:
            N=int(z['N']); assert x.shape[1]==N
            assert z['nrep'].item()==nrep and z['lock'].item()==fingerprint()
            assert z['regimes'].tolist()==expected(d) and z['m'].tolist()==METHODS
            assert z['budgets'].tolist()==BUDGETS and np.array_equal(z['raw'],rawids)
            inv.append((d,source,len(x),int(rawids[-1]+1) if org is None else len(x)+len(set(range(int(rawids[-1])+1))-set(rawids)),
                        N,np.unique(org).size if org is not None else 0,int((x.sum(axis=1)==0).sum())))
            exp_keys={'lock','nrep','regimes','m','budgets','raw','N'}
            for E in expected(d):
                er=[]
                for r in range(nrep):
                    k=f'{E}_{r}_'
                    exp_keys.update(k+s for s in ['source','target','pred','queries','blend','truth_counts'])
                    ss,tt=z[k+'source'],z[k+'target']; preds=z[k+'pred']; q=z[k+'queries']; c=z[k+'truth_counts']
                    assert preds.shape==(len(BUDGETS),len(METHODS),len(tt)) and np.isfinite(preds).all()
                    assert np.array_equal(ss,cohort(x,org,bi,E,r)[0]) and np.array_equal(tt,cohort(x,org,bi,E,r)[1])
                    assert np.array_equal(c,x[tt].sum(axis=1))
                    assert len(set(tt)&set(ss))==0 and len(tt)+len(ss)==len(x)
                    qq=np.split(q,np.cumsum(np.repeat(BUDGETS,4))[:-1]); assert len(qq)==4*len(BUDGETS)
                    for i,(S,b) in enumerate(zip(qq,np.repeat(BUDGETS,4))):
                        assert len(S)==len(np.unique(S))==b and S.min()>=0 and S.max()<N
                        if i>=4 and i%4<2: assert set(qq[i-4])<=set(S)
                    priority=rng(47,bi,PLAN['regimes'].index(E),r).random(N)
                    assert all(np.array_equal(np.argsort(priority)[:b],qq[i*4]) for i,b in enumerate(BUDGETS))
                    assert (z[k+'blend']>=0).all() and (z[k+'blend']<=1).all()
                    if E=='frontier':
                        assert x[ss].sum(axis=1).max()<c.min()
                        er.append((preds-c[None,None,:]/N)*100)
                    support.append((d,E,r,len(ss),len(tt),int(c.min()),int(c.max()),float(c.std(ddof=0)*100/N),
                                    int(np.unique(org[tt]).size) if org is not None else 0))
                    for i,b in enumerate(BUDGETS):
                        metrics,n_close,constant=evaluate(preds[i],c,N)
                        for m,values,cc in zip(METHODS,metrics,constant): rows.append((d,E,r,b,m,len(tt),n_close,int(cc),*values))
                if er:
                    err=np.stack(er)
                    for jj,b in enumerate(BUDGETS):
                        for ii,m in enumerate(METHODS):
                            for ti,rawrow in enumerate(rawids[tt]):
                                ev=err[:,jj,ii,ti]
                                calibration.append((d,b,m,rawrow,float(c[ti]*100/N),ev.mean(),ev.std(ddof=1),abs(ev).mean()))
            assert set(z.files)==exp_keys
    table=pd.DataFrame(rows,columns=['dataset','regime','rep','budget','method','n_target','n_close','rank_constant']+METRICS)
    exp={(d,g,r,b,m) for d in PLAN['benchmarks'] for g in expected(d) for r in range(nrep) for b in BUDGETS for m in METHODS}
    actual=set(table.iloc[:,:5].itertuples(index=False,name=None)); assert actual==exp and len(table)==len(exp)
    labels=['dataset','regime','rep','budget','method']
    mac=table.groupby(labels[1:],sort=False)[METRICS].mean().reset_index().assign(dataset='macro')
    long=pd.concat([table,mac],ignore_index=True)
    summ=long.groupby(['dataset','regime','budget','method'],sort=False)[METRICS].agg(['mean','std','count'])
    summ.columns=['_'.join(c) for c in summ.columns]
    summ=summ.reset_index()
    contrast=[]
    for (d,r,b), chunk in long.groupby(['dataset','regime','budget'],sort=False):
        per={key:frame.sort_values('rep') for key,frame in chunk.groupby('method',sort=False)}
        for a,c2 in PAIRS:
            for k in METRICS:
                dlt=per[a][k].to_numpy()-per[c2][k].to_numpy()
                dlt=dlt[np.isfinite(dlt)]
                num=len(dlt)
                if num<2: est=lo=hi=spread=np.nan
                else:
                    est,spread=dlt.mean(),dlt.std(ddof=1)
                    off=t.ppf(.975,num-1)*spread/np.sqrt(num)
                    lo,hi=est-off,est+off
                contrast.append((d,r,b,a,c2,k,est,lo,hi,num,spread))
    cnt=pd.DataFrame(inv,columns=['dataset','source','rows','inferred_raw','items','namespaces','zero_rows'])
    # Get raw row counts from files (the last raw row could itself be a duplicate).
    import joblib
    cnt['raw_rows']=[len(joblib.load(ROOT/'data'/f'{d}.jbl')) for d in cnt.dataset]
    cnt=cnt.drop(columns=['inferred_raw'])
    ctab=pd.DataFrame(contrast,columns=['dataset','regime','budget','a','b','metric','delta','lower','upper','n','sd'])
    stam=[]
    for key,frame in table.groupby(['dataset','regime','budget'],sort=False):
        sub=frame[frame.method==METHODS[0]]
        nt=sub.n_target.sum(); assert nt==frame.n_target.sum()//len(METHODS)
        stam.append((*key, len(sub), nt, sub.n_close.sum(), sub.n_target.min(),sub.n_target.max()))
    for name,frame in [('blocks',table),('macro_blocks',mac),('summary',summ),('contrasts',ctab),
        ('inventory',cnt),('support',pd.DataFrame(stam,columns=['dataset','regime','budget','n_blocks','target_instances','close_instances','min_targets','max_targets'])),
        ('split_diagnostics',pd.DataFrame(support,columns=['dataset','regime','rep','n_source','n_target','min_count','max_count','score_sd_pp','target_namespaces'])),
        ('frontier_by_target',pd.DataFrame(calibration,columns=['dataset','budget','method','row_id','truth_pp','bias_pp','sd_pp','mae_pp']))]:
        frame.to_csv(out/f'{name}.csv',index=False,float_format='%.15g')
    print('verified',len(exp),'trial-method-budget keys across',len(support),'replay blocks')

if __name__=='__main__':
    app=argparse.ArgumentParser()
    app.add_argument('--raw',type=Path,default=ROOT/'results/raw')
    app.add_argument('--out',type=Path,default=ROOT/'results/analysis')
    a=app.parse_args()
    analyze(a.raw,a.out)
