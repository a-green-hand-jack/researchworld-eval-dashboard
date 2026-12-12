"""Independently score primary saved forecasts against pinned original row values."""
import argparse
from pathlib import Path
from collections import Counter

import numpy as np
import pyarrow.parquet as pq

from .decoders import moments, covariance, softimpute
from .extract import read, dump
from .replay import load_scores, read_gzip


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--design',type=Path,default=Path('data/design'))
    p.add_argument('--local',type=Path,default=Path('data/local'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    tally=Counter()
    max_forecast_error, max_squared_error=0.,0.
    for suite in ('mteb','oll'):
        d=read(a.design/f'{suite}_splits.json')
        x=load_scores(d,a.local,'production')
        k=d['primary_k']
        for f in d['folds']:
            fold,scope,h=f['fold'],f['scope'],f['history']
            store=a.input/f'{suite}-{fold}'
            log=read_gzip(store/'fits.json.gz')['deploy']
            history=log['decoders'][scope]
            if history['history']!=[d['row_ids'][j] for j in h]:
                raise ValueError('decoder refit history differs from frozen IDs')
            fam=np.asarray(d['lineage'])[h]
            mu,cv,_=moments(x[h],fam)
            s,_=covariance(cv,history['gauss_shrink'])
            v,_=softimpute(x[h],mu,fam,history['rank_cap'],history['fraction'])
            ridge=history['ridge']
            arms=('deploy','joint-trainref','joint-aopt')
            t=pq.read_table(store/'cases.parquet',filters=[('k','=',k),('regime','in',list(arms))])
            for r in t.to_pylist():
                p,q,i=r['probes'],r['targets'],r['row']
                if not np.isfinite(x[i,p]).all() or not np.isfinite(x[i,q]).all():
                    raise ValueError('complete cohort lost observed probe or outcome')
                known=x[i,p]-mu[p]
                if r['actual_method']=='LR-QR':
                    a0=v[p,:]; b0=v[q,:]
                    delta=b0@np.linalg.solve(a0.T@a0+ridge*np.eye(v.shape[1]),a0.T@known)
                else:
                    delta=s[np.ix_(q,p)]@np.linalg.solve(s[np.ix_(p,p)],known)
                pred=np.clip(mu[q]+delta,0,1)
                se=(x[i,q]-pred)**2
                ef=float(np.max(np.abs(pred-r['forecast'])))
                el=float(np.max(np.abs(se-r['se'])))
                if max(ef,el)>5e-11:
                    raise ValueError(f'independent rescore disagrees {suite}/{fold} with {r}')
                tally[suite+'_cases']+=1
                tally[suite+'_target_losses']+=len(q)
                max_forecast_error=max(max_forecast_error,ef)
                max_squared_error=max(max_squared_error,el)
    dump(a.out,{'cases_and_targets':dict(tally),'max_forecast_difference':max_forecast_error,
                'max_squared_error_difference':max_squared_error,'absolute_tolerance':5e-11,
                'scope':'deployment and both unchanged jointly unrun comparisons at the primary budgets, direct affine/ridge solve and independent source-truth scorer'})


if __name__=='__main__':
    main()
