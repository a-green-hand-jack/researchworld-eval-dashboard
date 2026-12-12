"""Export one deterministic actual MTEB row for a worked target-set trace."""
import argparse
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

from .extract import dump, read
from .replay import load_scores


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--design',type=Path,default=Path('data/design'))
    p.add_argument('--local',type=Path,default=Path('data/local'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    d=read(a.design/'mteb_splits.json')
    x=load_scores(d,a.local,'production')
    k=d['primary_k']
    names=d['tasks']
    ret=None
    for f in d['folds']:
        fol=f['fold']
        base=a.input/f'mteb-{fol}'/'cases.parquet'
        wanted=pq.read_table(base,filters=[('regime','in',['deploy','joint-trainref','joint-aopt','audit-0']),('method','in',['XF-RISK','TRAIN-REF','AOPT-GAUSS']),('k','=',k),('draw','=',0)])
        row={ (r['regime'],r['method'],r['row']):r for r in wanted.to_pylist() }
        for i in f['complete_test']:
            deploy_a=row[('deploy','XF-RISK',i)]
            rival=next((m for m in ('TRAIN-REF','AOPT-GAUSS') if set(row[('deploy',m,i)]['probes'])!=set(deploy_a['probes'])),None)
            if rival is None:
                continue
            policy=('XF-RISK',rival)
            jreg='joint-trainref' if rival=='TRAIN-REF' else 'joint-aopt'
            ret={'suite':'mteb','fold':fol,'row':i,'row_id':d['row_ids'][i],'family':d['lineage'][i],
                 'k':k,'selection_rule':'lowest fold then lexicographically first row ID with a differing panel; prefer TRAIN-REF to AOPT-GAUSS (no error-based filtering)',
                 'archive_scale':'normalized scores, [0,1]',
                 'actual_scores':{t:float(v) for t,v in zip(names,x[i])}, 'regimes':{}}
            for reg in ('deploy',jreg,'audit-0'):
                ret['regimes'][reg]={}
                for m in policy:
                    y=row[(reg,m,i)]
                    ret['regimes'][reg][m]={'key':[d['suite'],fol,reg,m,k,0,i],'actual_method':y['actual_method'],
                        'probes':[names[j] for j in y['probes']],
                        'targets':{names[j]:{'forecast':pred,'squared_error':se,'mean_anchor_squared_error':mse}
                                   for j,pred,se,mse in zip(y['targets'],y['forecast'],y['se'],y['mean_se'])}}
            break
        if ret is not None:
            break
    dump(a.out,ret if ret is not None else {'status':'unavailable','reason':'no two compared MTEB panels differed at primary k'})


if __name__=='__main__':
    main()
