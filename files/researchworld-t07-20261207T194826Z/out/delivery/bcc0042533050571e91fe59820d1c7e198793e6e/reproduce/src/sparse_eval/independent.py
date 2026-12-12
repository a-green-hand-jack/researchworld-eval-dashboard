"""Independent primary replay calculation, using SciPy mean intervals and an ordinal loop."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import sem,t

from .run import load_config


def signs(row):
    r=np.empty(len(row),dtype=int)
    idx=sorted(range(len(row)),key=lambda k:(row[k],k))
    low=-np.inf
    group=-1
    for i in idx:
        if row[i]>low+1e-12:
            group+=1
            low=row[i]
        r[i]=group
    return r


def independently_derive(root):
    sp,_=load_config('publisher_openllm')
    maes=[]; ranks=[]
    for b in sp['benchmarks']['publisher_openllm']:
        maes_b=[]; ranks_b=[]
        for f in sp['folds']['publisher_openllm']:
            p0=root/'publisher_openllm'/b/f'fold{f}'/'predictions.npz'
            with np.load(p0,allow_pickle=False) as f0:
                names=list(f0['arms_50'])
                pred=f0['pred_50'][:,:,[names.index('aipw_equation'),names.index('strat_crossfit')]]
                counts=f0['truth_counts']; total=int(f0['n_items']); truth=counts/total
            d=(np.abs(pred[:,:,0]-truth)-np.abs(pred[:,:,1]-truth))*100
            maes_b.append(d)
            low,high=np.where(counts[:,None]<counts)
            if len(low):
                byarm=[]
                for arm in (0,1):
                    rk = np.array([signs(a) for a in pred[:,:,arm]])
                    minus = rk[:,high]-rk[:,low]
                    byarm.append(100*((minus<0).sum(axis=1)+0.5*(minus==0).sum(axis=1))/len(low))
                ranks_b.append(byarm[0]-byarm[1])
        maes.append(np.concatenate(maes_b,axis=1).mean(axis=1))
        if ranks_b:
            ranks.append(np.mean(ranks_b,axis=0))
    return dict(mae=np.mean(maes,axis=0),pair_loss=np.mean(ranks,axis=0))


def independently_check(work,results):
    seq=independently_derive(work)
    with (results/'contrasts.csv').open() as f:
        table=list(csv.DictReader(f))
    out={}
    for endpoint,v in seq.items():
        out[endpoint]={}
        for level in (.95,.975):
            p=next(d for d in table if d['panel']=='publisher_openllm' and d['benchmark']=='macro' and d['k']=='50'
                   and d['contrast']=='primary' and d['endpoint']==endpoint and float(d['level'])==level)
            ci=t.interval(level,len(v)-1,loc=v.mean(),scale=sem(v))
            fields=dict(estimate=v.mean(),mcse=sem(v),lo=ci[0],hi=ci[1],n_replays=len(v))
            for field,x in fields.items():
                np.testing.assert_allclose(float(p[field]),x,rtol=0.,atol=5e-12)
            out[endpoint][str(level)]={k:float(x) for k,x in fields.items()}
    with (results/'publisher_sensitivity.csv').open() as f:
        for row in csv.DictReader(f):
            if row['benchmark']=='macro' and row['contrast']=='primary' and row['endpoint'] in seq:
                np.testing.assert_allclose(float(row['unweighted']),seq[row['endpoint']].mean(),atol=5e-12,rtol=0.)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('results',type=Path)
    a=p.parse_args()
    print(json.dumps(independently_check(a.work,a.results),indent=2,sort_keys=True))

if __name__=='__main__':
    main()
