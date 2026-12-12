#!/usr/bin/env python3
"""Matched availability contrasts on already-scored complete-roster replays.

Random is the prespecified stress replay draw 0, not the 24-draw primary
expected-random contrast. No fits or panel searches are changed here.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import config as cf
from summarize import Clusters


def check(runs,out):
    effect=[]; returns=[]
    names=('pooled','group_tail','random')
    conditions=('dense','MCAR40','blocked_task_type')
    for ds,s in cf.SPECS.items():
        k=s['focal']
        for co in ('primary','broad'):
            rows=[]; all_families=set()
            for seed in (cf.SEEDS if co=='primary' else cf.SEEDS[:1]):
                path=runs/co/ds/str(seed)/'blocked'
                ids=pd.read_csv(path/'rows.csv').set_index('row_id')
                all_families.update(ids.family.unique())
                d=pq.read_table(path/'cases.parquet',filters=[('mode','=','stress'),('k','=',k)],
                    columns=['row','target','rotation','method','decoder','condition','draw','n_returned',
                             'attempt_bits','returned_bits','pred','truth']).to_pandas()
                assert all(d['decoder'].eq('cov')) and all(d.draw.eq(0))
                d['family']=d.row.map(ids.family)
                rows.append(d.assign(seed=seed))
            d=pd.concat(rows,ignore_index=True)
            keys=['family','row','seed','rotation','target']; defs=['method','condition']
            w=d.assign(ae=100*np.abs(d.pred-d.truth)).pivot(index=keys,columns=defs,values='ae')
            # Every method/mask has a prediction for exactly the same cases.
            assert w.shape[1]==len(names)*len(conditions) and not w.isna().any().any()
            t=d.groupby(keys).truth.agg(['min','max']);np.testing.assert_array_equal(t['min'],t['max'])
            cl=Clusters(all_families)
            support=dict(n_rows=d.row.nunique(),n_families=d.family.nunique(),
                        n_cells=d[['row','target']].drop_duplicates().shape[0],n_paired_prediction_records=len(w))
            for condition in conditions:
                dif={'random_minus_pooled':w['random',condition]-w['pooled',condition]}
                if condition!='dense':
                    dif.update({method:w[method,condition]-w[method,'dense'] for method in names})
                    dif['random_minus_pooled_interaction']=dif['random']-dif['pooled']
                for method,x in dif.items():
                    # Cells -> row/seed -> row (seed average) -> family, preserving the common denominator.
                    vals=x.groupby(level=['family','row','seed']).mean().groupby(level=['family','row']).mean().groupby(level='family').mean()
                    estimate,lo,hi=cl.stats(vals.reindex(cl.families).to_numpy())
                    effect.append(dict(dataset=ds,cohort=co,k=k,mask=condition,comparison=method,
                                       estimate=estimate,lo=lo,hi=hi,random_draw=0,**support))
            qcols=['family','row','seed','rotation','method','condition']
            z=d[qcols+['n_returned','attempt_bits','returned_bits']].drop_duplicates()
            assert not z.duplicated(qcols).any()
            pp=z.pivot(index=qcols[:-1],columns='condition',values='attempt_bits')
            np.testing.assert_array_equal(pp.dense,pp.MCAR40)
            np.testing.assert_array_equal(pp.dense,pp.blocked_task_type)
            for (method,condition),rr in z.groupby(defs):
                family_macro=(rr.groupby(['family','row','seed']).n_returned.mean().groupby(level=['family','row']).mean()
                              .groupby(level='family').mean()).mean()
                returns.append(dict(dataset=ds,cohort=co,k=k,method=method,condition=condition,
                      structured_type=s['structured_type'],row_replays=len(rr),mean_returned=rr.n_returned.mean(),
                      family_macro_returned=family_macro, total_returned=int(rr.n_returned.sum()),
                      no_return_fraction=rr.n_returned.eq(0).mean(),mean_return_fraction=rr.n_returned.mean()/k,**support))
    pd.DataFrame(effect).to_csv(out/'availability_contrasts.csv',index=False)
    pd.DataFrame(returns).to_csv(out/'availability_returns.csv',index=False)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('runs',type=Path);p.add_argument('results',type=Path);a=p.parse_args()
    check(a.runs,a.results)
