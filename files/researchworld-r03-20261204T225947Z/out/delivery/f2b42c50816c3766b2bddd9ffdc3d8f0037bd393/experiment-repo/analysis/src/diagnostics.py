"""Cohort/cell coverage and fixed-target task/support sensitivity tables."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from summarize import by_family, ci, index_draws


def art(p):
    return [int(j) for j in p.split(',') if j]


def slices(data,run,output):
    out=[]
    for ds,h in [('mteb',4),('oll',2)]:
        tt=pd.read_csv(data/f'{ds}_roster.csv'); rr=pd.read_csv(data/f'{ds}_rows.csv')
        all_=[]
        for file in (run/ds).glob('*/*/*/fit.json'):
            path=file.parent
            panel=pd.read_parquet(path/'panels.parquet').query('protocol == "common" and k == @h and decoder == "cov"')
            rc=pd.read_parquet(path/'row_cases.parquet').set_index('pred_idx')
            with np.load(path/'predictions.npz',allow_pickle=False) as a:
                pred,truth,rows,pair=(a[k] for k in ('prediction','truth','row','pair_support'))
            n,p=truth.shape
            for ob in panel.itertuples(index=False):
                t=art(ob.target); s=art(ob.panel)
                vals=np.abs(truth[:,t]-pred[ob.pred_idx][:,t])*100
                avail=np.isfinite(truth[:,s])
                support=(avail.astype(float)@pair[np.ix_(s,t)])/np.maximum(avail.sum(axis=1),1)[:,None]
                masks={('task_type',kind):np.broadcast_to((tt.task_type.iloc[t]==kind).to_numpy(),vals.shape)
                       for kind in set(tt.task_type.iloc[t])}
                any_ret=avail.any(axis=1)[:,None]
                masks.update({('returned_pair_support','no_returned_probe'):np.broadcast_to(~any_ret,vals.shape),
                              ('returned_pair_support','lt20'):any_ret & (support<20),
                              ('returned_pair_support','ge20'):any_ret & (support>=20)})
                for (axis,level),ma in masks.items():
                    take=ma & np.isfinite(vals)
                    count=take.sum(axis=1)
                    err=np.where(take,vals,0.).sum(axis=1)
                    keep=count>0
                    if keep.any():
                        all_.append(pd.DataFrame(dict(dataset=ds,regime=ob.regime,policy=ob.policy,k=h,axis=axis,level=level,
                                                      seed=ob.seed,rotation=ob.rotation,row=rows[keep],family=rr.family.iloc[rows[keep]].to_numpy(),
                                                      mae=err[keep]/count[keep],count=count[keep])))
        d=pd.concat(all_,ignore_index=True)
        for key,g in d.groupby(['dataset','regime','policy','k','axis','level'],sort=True):
            gg=g.groupby(['seed','rotation','row','family'],as_index=False).agg(mae=('mae','mean'),count=('count','mean'))
            f,_=by_family(gg,['mae']); v=f.mae.to_numpy(); ci0,ci1=ci(v[index_draws(len(v))].mean(axis=1))
            out.append(dict(zip(['dataset','regime','policy','k','axis','level'],key), estimate=v.mean(),lo=ci0,hi=ci1,
                            families=len(v),rows=gg.row.nunique(),slice_target_events_success_draw_weighted=gg['count'].sum(),
                            interpretation='conditional_descriptive_subset_not_common_policy_population' if key[4]=='returned_pair_support'
                            else 'same_task_type_common_targets'))
    pd.DataFrame(out).to_csv(output/'slices.csv',index=False,float_format='%.10g')


def catalogue(ds, data, output):
    info=[]
    def emit(dataset,scope,stat,n):
        info.append(dict(dataset=dataset,scope=scope,quantity=stat,count=n))
    cat=json.loads((data/'mteb_catalogue.json').read_text())
    for key,n in cat.items():
        if key=='exclusion_counts':
            for why,n0 in n.items():
                emit('mteb','catalogue_roster_task_file_status',why,n0)
        else:
            emit('mteb','catalogue',key,n)
    rev=pd.read_csv(data/'mteb_revision_audit.csv')
    for why,nn in rev.cohort.value_counts().items():
        emit('mteb','revision_audit',why,int(nn))
    ep=pd.read_parquet(data/'mteb_endpoints.parquet')
    task=pd.read_csv(data/'mteb_roster.csv')
    rr=pd.read_csv(data/'mteb_rows.csv')
    final=ep.query('status=="ok"').merge(rr[['model','model_revision']],on=['model','model_revision'])
    final=final[final.task.isin(task.task)]
    for version,count in final.mteb_version.fillna('unreported').value_counts().items():
        emit('mteb','primary_cell_mteb_version',version,int(count))
    oll=pd.read_csv(data/'oll_lineage_audit.csv')
    emit('oll','catalogue','source_rows',len(oll))
    for why,nn in oll.reason.value_counts().items():
        emit('oll','row_audit',why,int(nn))
    cov=[]
    for name in ds:
        dn='mteb' if name=='mteb_related_tasks' else name
        row=pd.read_csv(data/f'{dn}_rows.csv'); task=pd.read_csv(data/f'{dn}_roster.csv')
        mask=np.isfinite(np.load(data/f'{dn}_matrix.npy',allow_pickle=False))
        for stat,n in {'rows':len(row),'tasks':len(task),'families':row.family.nunique(),
                       'observed_cells':mask.sum(),'possible_cells':mask.size,
                       'verified_rows':row.provenance.eq('verified').sum(),'proxy_rows':row.provenance.eq('proxy').sum(),
                       'unknown_rows':row.provenance.eq('unknown').sum(),
                       'verified_blocks':row[row.provenance.eq('verified')].family.nunique(),
                       'min_labels_per_row':mask.sum(axis=1).min(),'max_labels_per_row':mask.sum(axis=1).max(),
                       'largest_group_rows':row.family.value_counts().iloc[0]}.items():
            emit(name,'scoring_cohort',stat,n)
        known_block=row[row.provenance.eq('verified')]
        for f,g in row.groupby('family'):
            emit(name,'block_size',f,len(g))
        for j,t in enumerate(task.itertuples(index=False)):
            cov.append(dict(dataset=name,**t._asdict(),observed_rows=int(mask[:,j].sum()),
                            observed_family_n=row.loc[mask[:,j],'family'].nunique(),
                            units='canonical_(raw-lower)/(upper-lower)'))
    pd.DataFrame(info).to_csv(output/'data_audit.csv',index=False)
    pd.DataFrame(cov).to_csv(output/'endpoint_units.csv',index=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--runs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--datasets',nargs='+',required=True)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True)
    catalogue(a.datasets,a.prepared,a.output)
    slices(a.prepared,a.runs,a.output)


if __name__=='__main__':
    main()
