"""Replicated cap, margin, score-scale, inclusion, and task-deletion checks."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from census import ABS,LEAD,PROP,bounds,calc_rows,check_witnesses,keys,targets,threshold_modes
from inputs import check_sources,parse_helm,parse_hf
from solver import batch


def variant(design,name,x,ids,base_tr=None,eps=LEAD,caps=(.10,1.),law='absolute',omitted=None,modes=(0,1,2)):
    d=x.shape[1]
    s,t,l,rank=targets(x,eps=eps)
    thresholds=threshold_modes(s,t)
    ch=~l[:,:2].any(axis=1)
    nr=rank<=(len(x)+9)//10
    common=(np.concatenate(thresholds[1:],axis=1).max(1)<=1)
    m=dict(all=ch,near=ch&nr,valid=ch&common,valid_near=ch&nr&common)
    fx=fxnear=np.zeros(len(x),bool)
    if base_tr is not None:
        h=base_tr.reindex(ids)
        fx=h.paired_median.fillna(False).to_numpy(bool)
        fxnear=fx & h.near.fillna(False).to_numpy(bool)
        m.update(fixed=fx,fixed_near=fxnear,fixed_valid=fx&common,fixed_valid_near=fxnear&common)
    both_current_fixed=fx & ch
    common_row=dict(board=name,design=design,omitted=omitted or '',d=d,eps=eps)
    churn=dict(**common_row,eligible=len(ids),n_pair=int(ch.sum()),n_near=int((ch&nr).sum()),
            n_valid=int((ch&common).sum()),n_base=int(fx.sum()),n_intersect=int(both_current_fixed.sum()),
            new_leaders=int((fx&~ch).sum()),new_challengers=int((ch&~fx).sum()) if base_tr is not None else None,
            mean_leaders=';'.join(np.array(ids)[l[:,0]]),median_leaders=';'.join(np.array(ids)[l[:,1]]))
    case=[]; grid=[]
    ksel=np.array(keys(d))
    for c in caps:
        a=bounds(x,c,law=law)
        for tt in modes:
            th=thresholds[tt][:,:2]
            mode=['actual','mean_gap','median_gap'][tt]
            cost,w=batch(x,a,th,np.array([0,1]))
            check_witnesses(x,a,th,np.array([0,1]),cost,w)
            for k in ksel:
                case.append(pd.DataFrame(dict(**common_row, cap_law=law,mode=mode,cap=c,k=k,id=ids,paired=ch,near=nr,
                    fixed=fx,fixed_near=fxnear,valid=common,leader_mean=l[:,0],leader_median=l[:,1],
                    base_mean=s[:,0],base_median=s[:,1],t_mean=th[:,0],t_median=th[:,1],cost_mean=cost[:,0,k],cost_median=cost[:,1,k])))
            for q in calc_rows(name,'median',mode,law,c,ksel,m,cost):
                # The main census has a numeric threshold bracket; this sensitivity grid does not.
                q.pop('ambiguous_rows')
                grid.append(dict(design=design,omitted=omitted or '',eps=eps,**q))
    return case,grid,churn


def run(data,out):
    cases=[]; grid=[]; churn=[]
    def add(*args,**kwargs):
        cs,g,h=variant(*args,**kwargs); cases.extend(cs); grid.extend(g); churn.append(h)
    for b in (parse_helm(data),parse_hf(data)):
        _,_,l,r=targets(b.x)
        tr=pd.DataFrame(dict(paired_median=~l[:,:2].any(axis=1),near=r<=(len(b.x)+9)//10),index=b.ids)
        add('proportional_headroom',b.name,b.x,b.ids,base_tr=tr,caps=PROP,law='proportional')
        for eps in (0.,1e-3):
            add('lead_margin',b.name,b.x,b.ids,base_tr=tr,eps=eps,caps=ABS)
        for j,t in enumerate(b.tasks):
            add('task_deleted',b.name,np.delete(b.x,j,axis=1),b.ids,base_tr=tr,omitted=t,caps=(.10,))
        if b.name=='hf':
            for des,b1 in [('raw_scale',parse_hf(data,raw=True)),('include_flagged',parse_hf(data,include_flags=True))]:
                add(des,b.name,b1.x,b1.ids,base_tr=tr,caps=ABS)
        print(b.name,'variants done',flush=True)
    out.mkdir(parents=True,exist_ok=True)
    pd.concat(cases,ignore_index=True).to_parquet(out/'variant_cases.parquet',index=False)
    pd.DataFrame(grid).to_csv(out/'variant_grid.csv',index=False)
    pd.DataFrame(churn).to_csv(out/'variant_cohort.csv',index=False)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); check_sources(a.data); run(a.data,a.out)


if __name__=='__main__':
    main()
