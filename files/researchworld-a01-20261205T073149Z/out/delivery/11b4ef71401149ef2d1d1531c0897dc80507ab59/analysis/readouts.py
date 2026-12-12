"""Derived cap brackets and deterministic explanatory examples from checked cases."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from census import ABS,BUDGET_PP,keys,passes
from inputs import check_sources,parse_helm,parse_hf


def cap_brackets(b,loc):
    f=pd.read_parquet(loc/'cases.parquet')
    f=f[(f['mode']=='actual') & (f.comparison=='median')]
    t=pd.read_parquet(loc/'targets.parquet')
    d=len(b.tasks); n=len(b.ids)
    assert len(f)==n*(d+1)*len(ABS)
    a=f[['cost_mean','cost_other']].to_numpy().reshape(len(ABS),n,d+1,2)
    out=[]
    for bp in BUDGET_PP:
        z=passes(a,d,bp)
        for j,r in enumerate(('mean','median')):
            first=np.where(z[...,j].any(0),z[...,j].argmax(0),len(ABS))
            upper=np.r_[ABS,np.inf][first]; lower=np.r_[0.,ABS][first]
            already=passes(a[0,:,0,j],d,bp)
            upper[already,:]=0.
            out.append(pd.DataFrame(dict(board=b.name,d=d,id=np.repeat(t.id,d+1),k=np.tile(np.arange(d+1),n),rule=r,
                paired=np.repeat(t.paired_median,d+1),near=np.repeat(t.near,d+1),budget_avg_pp=bp,
                smallest_tested_passing_cap=upper.ravel(),previous_tested_cap=lower.ravel(),
                no_cap_suffices=(first==len(ABS)).ravel(),already_met=np.repeat(already,d+1))))
    return pd.concat(out,ignore_index=True)


def examples(b,loc):
    p=pd.read_parquet(loc/'cases.parquet')
    t=pd.read_parquet(loc/'targets.parquet')
    d=len(b.tasks); c=.1; budget=1.
    wz=np.load(loc/'witnesses_3.npz')
    out=[]
    for k in keys(d):
        view=p[(p.comparison=='median') & (p.cap==c) & (p.k==k) & p.paired]
        ids=view[view['mode']=='actual'].row.to_numpy()
        states=[]
        for mode in ('actual','mean_gap','median_gap'):
            g=view[view['mode']==mode]
            assert np.array_equal(ids,g.row)
            hit=passes(g[['cost_mean','cost_other']].to_numpy(),d,budget)
            states.append(hit[:,0].astype(int)+2*hit[:,1].astype(int))
        act,am,ad=states
        for state,name in [(1,'mean_only'),(2,'median_only')]:
            selected=np.where(act==state)[0]
            if len(selected)==0: continue
            ranked=np.lexsort((np.array(b.ids)[ids[selected]],t.rank_mean.to_numpy()[ids[selected]]))
            select=[selected[ranked][0]]
            persist=selected[(am[selected]==state)&(ad[selected]==state)]
            if len(persist):
                pr=np.lexsort((np.array(b.ids)[ids[persist]],t.rank_mean.to_numpy()[ids[persist]]))
                if persist[pr[0]]!=select[0]: select.append(persist[pr[0]])
            for v in select:
                i=ids[v]; x=b.x[i]; caps=np.minimum(c,1-x); e=t.iloc[i]; fs=view[view.row==i].set_index('mode')
                for mode in ('actual','mean_gap','median_gap'):
                    row=fs.loc[mode]; w=wz[f'median_{mode}_delta'][i,:,k,:]
                    f0,f1=row.cost_mean,row.cost_other
                    medx=np.sort(x); med_u=np.sort(x+w[1])
                    low,high=(d-1)//2,d//2
                    r=int(d//2+1-np.sum(x>=row.t_other-1e-12)) if d%2 else None
                    elig=int(np.sum((x<row.t_other-1e-12)&(x+caps>=row.t_other-1e-12))) if d%2 else None
                    out.append(dict(board=b.name,d=d,k=k,cap=c,budget_avg_pp=budget,id=b.ids[i],actual_state=name,
                        rank_mean=e.rank_mean,persists=(am[v]==ad[v]==state),mode=mode,
                        t_mean=row.t_mean,t_median=row.t_other,base_mean=e.base_mean,base_median=e.base_median,
                        mean_required_sum=d*(row.t_mean-e.base_mean),max_k_gain_sum=np.sort(caps)[-k:].sum(),
                        median_base_low=medx[low],median_base_high=medx[high],
                        median_witness_low=med_u[low] if np.isfinite(f1) else None,median_witness_high=med_u[high] if np.isfinite(f1) else None,
                        median_crossing_quota=r,median_eligible_crossings=elig,
                        cost_mean=f0,cost_median=f1,
                        edited_median_tasks=';'.join(np.array(b.tasks)[w[1]>1e-12]),
                        edited_mean_tasks=';'.join(np.array(b.tasks)[w[0]>1e-12])))
    return pd.DataFrame(out)


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True)
    p.add_argument('--census',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); check_sources(a.data); a.out.mkdir(exist_ok=True,parents=True)
    cs=[]; es=[]
    for b in [parse_helm(a.data),parse_hf(a.data)]:
        cs.append(cap_brackets(b,a.census/b.name)); es.append(examples(b,a.census/b.name))
    pd.concat(cs,ignore_index=True).to_parquet(a.out/'cap_brackets.parquet',index=False)
    pd.concat(es,ignore_index=True).to_csv(a.out/'examples.csv',index=False)


if __name__=='__main__':
    main()
