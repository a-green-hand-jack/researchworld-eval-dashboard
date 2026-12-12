"""Fit a static whole-task panel, or infer a new row using only its returned probe scores.

History is a Parquet DataFrame of [0,1] scores indexed by row ID with tasks as columns.
Families is a Parquet table with `row` and `family`, e.g. from cohort.py. For an
unrelated matrix, document your own score transforms and component provenance first.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run import inner_fits
from panels import Gaussian, pooled_path, transfer_path


def fit(scores,groups,policy,k,seed):
    x=pd.read_parquet(scores)
    val=x.to_numpy()
    assert x.index.is_unique and x.columns.is_unique and ((np.isnan(val)|((val>=0)&(val<=1))).all())
    n,d=val.shape
    if not 0<=k<d:
        raise ValueError('k must leave at least one unqueried task')
    # Gaussian state batches masks by signed 64-bit bitset; the largest paper k is 16.
    if k>=63:
        raise ValueError('this implementation requires k<=62')
    if n<2:
        raise ValueError('need historical rows')
    dec=Gaussian.fit(val)
    panel=[]
    history=[]
    if k:
        cand=list(range(d))
        if policy=='pooled':
            panel=pooled_path(dec.cov,cand,None,k)
        else:
            if groups is None:
                raise ValueError('transfer policies require historical lineage components')
            grp=pd.read_parquet(groups).set_index('row').loc[x.index,'family']
            if grp.nunique()<4 or grp.isna().any():
                raise ValueError('transfer policies need at least four known lineage components')
            _,_,models=inner_fits(val,grp.to_numpy(),seed)
            panel,history=transfer_path(val,grp.to_numpy(),models['blocked'],cand,None,k,float(policy=='transfer_tail')*.5)
    tasks=list(x.columns)
    return dict(tasks=tasks,attempted_panel=[tasks[j] for j in panel],mean=dec.mu.tolist(),covariance=dec.cov.tolist(),n_history=n,policy=policy,seed=seed,history=history)


def predict(model,returns):
    m=json.loads(model.read_text())
    e=json.loads(returns.read_text())
    tasks=m['tasks']; panel=m['attempted_panel']
    if not set(e)<=set(panel):
        raise ValueError('only the originally chosen probe scores may be supplied')
    x=np.full((1,len(tasks)),np.nan)
    for name,value in e.items():
        if value is None:
            continue
        if not isinstance(value,(float,int)) or not 0<=value<=1:
            raise ValueError(f'{name}: expected [0,1] or null')
        x[0,tasks.index(name)]=value
    mod=Gaussian(np.asarray(m['mean']),np.asarray(m['covariance']))
    predictions=mod.predict(x,[tasks.index(name) for name in panel])[0]
    return dict(attempted_panel=panel,returned=[t for t in panel if t in e and e[t] is not None],predictions={t:float(v) for t,v in zip(tasks,predictions) if t not in panel})


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__)
    cmd=p.add_subparsers(required=True,dest='cmd')
    a=cmd.add_parser('fit')
    a.add_argument('scores',type=Path)
    a.add_argument('output',type=Path)
    a.add_argument('--groups',type=Path)
    a.add_argument('--policy',choices=['pooled','transfer_mean','transfer_tail'],default='transfer_tail')
    a.add_argument('-k',type=int,required=True)
    a.add_argument('--seed',type=int,default=1701)
    b=cmd.add_parser('predict')
    b.add_argument('model',type=Path)
    b.add_argument('returns',type=Path)
    v=p.parse_args()
    if v.cmd=='fit':
        v.output.write_text(json.dumps(fit(v.scores,v.groups,v.policy,v.k,v.seed),indent=2)+'\n')
    else:
        print(json.dumps(predict(v.model,v.returns),indent=2))
