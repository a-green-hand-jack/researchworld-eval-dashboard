"""Conditional-on-primary-fit/threshold premise-paired bootstrap for discrete C4."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from .chaos import FILES, SCORES
from .common import LEVELS, POLICIES, rng, jsonl

B_REPS=10000


def ci(b):
    return np.quantile(b,[.025,.975]).tolist() if b is not None else None


def compute(path,corpus,split,co):
    f=pd.read_parquet(path); f=f.sort_values(['uid','level','policy','score'])
    n=f.uid.nunique(); batch=len(LEVELS)*len(POLICIES)*len(SCORES)
    if len(f)!=n*batch: raise ValueError('missing pairs')
    z=f.iloc[::batch].group.to_numpy()
    metrics={'coverage':'hit','coverage_strict':'hit_if_strict','occupancy':'grid_count','occupancy_strict':'grid_count_strict',
             'rank_fallback':'rank_fallback','saturation':'score_saturated','cal_lt':'cal_below_cutoff','cal_ties':'cal_at_cutoff',
             'n_cal':'cal_n'}
    cols=f.iloc[:batch][['level','policy','score']].itertuples(index=False,name=None); index=dict((k,i) for i,k in enumerate(cols))
    a=np.stack([f[col].to_numpy().astype(float).reshape(n,batch)/(len_grid if name.startswith('occupancy') else 1)
                for name,col in metrics.items() for len_grid in [int(f.grid_n.iloc[0])]],axis=-1)
    # Unstratified holdout premise resampling within corpus, pairing all columns.
    b=None if split else rng(62,co).multinomial(n,np.full(n,1/n),size=B_REPS).astype(float)
    rows=[]; contrasts=[]
    for group,mask in [('all',np.ones(n,bool)),('low',z==0),('high',z==1)]:
        denom=int(np.sum(mask)); av=a[mask].mean(axis=0); 
        if b is not None:
            weights=b[:,mask]; D=weights.sum(axis=1);
            if np.any(D==0): raise ValueError('a premise bootstrap sample had empty group');
            boot=(weights@(a[mask].reshape(denom,-1))).reshape(B_REPS,batch,-1)/D[:,None,None]
        else: boot=None
        for p,i in index.items():
            for k,met in enumerate(metrics):
                rows.append(dict(corpus=corpus,split=split,group=group,level=p[0],policy=p[1],score=p[2],metric=met,
                                 estimate=av[i,k],test_n=denom,interval=ci(boot[:,i,k]) if boot is not None else None))
        pairs=[('pooled',sc,'pooled','raw') for sc in SCORES if sc!='raw']+ [('group',sc,'pooled',sc) for sc in SCORES]
        for l in LEVELS:
            for a_pol,a_sc,b_pol,b_sc in pairs:
                i,j=index[l,a_pol,a_sc],index[l,b_pol,b_sc]
                for met in ('coverage','occupancy'):
                    k=list(metrics).index(met)
                    contrasts.append(dict(corpus=corpus,split=split,group=group,level=l,policy_first=a_pol,score_first=a_sc,
                                          policy_second=b_pol,score_second=b_sc,metric=met,estimate=av[i,k]-av[j,k],test_n=denom,
                                          interval=ci(boot[:,i,k]-boot[:,j,k]) if boot is not None else None))
    return rows,contrasts


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--source',type=Path,required=True)
    p.add_argument('--splits',type=int,default=10); a=p.parse_args(); means=[]; diffs=[]
    for co,corpus in enumerate(FILES):
        for s in range(a.splits):
            r,c=compute(a.source/f'{corpus}-{s:02d}.parquet',corpus,s,co); means+=r; diffs+=c
    jsonl(a.out/'means.jsonl',means); jsonl(a.out/'paired.jsonl',diffs)


if __name__=='__main__':
    main()
