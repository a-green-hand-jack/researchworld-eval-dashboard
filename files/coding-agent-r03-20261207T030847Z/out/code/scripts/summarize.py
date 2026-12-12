"""Model-weighted paired summaries and fixed-fit group-reweighting."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

RUN=Path('runs'); OUT=Path('results'); OUT.mkdir(exist_ok=True)
BASE={'mteb-natural':'MTEB','mteb-thin':'MTEB (thin)','open-natural':'Open LLM','helm-natural':'HELM Lite'}
METHODS=('prior','random','trace','entropy','static','overlap_off','factor','knn')


def criteria(curve, tol):
    return next((int(k) for k in curve.index if (curve.loc[k:]<=tol).all()), None)

def group_boot(z,weights,groups):
    # z indexed by (group,model), no missingness within the vector of paired methods.
    sats=z.groupby(level='group').sum().reindex(groups,fill_value=0)
    n=z.groupby(level='group').size().reindex(groups,fill_value=0)
    w=weights @ n.to_numpy(); w=w[:,None]
    return np.divide(weights @ sats.to_numpy(),w,out=np.full((len(weights),z.shape[1]),np.nan),where=w>0)

def summarize(df,el,universe):
    result=[]; drows=[]; tails=[]; bootpoints={}; summary={}; sens=[]
    for pn,board in df.groupby('panel',sort=False):
        source=pn.split('-')[0]; er=el[el.panel==pn]; gs=sorted(er.group.unique()); ng=len(gs)
        weights=np.random.default_rng(19427).multinomial(ng,np.repeat(1/ng,ng),size=4000).astype(float)
        support={}; ks=sorted(board.k.unique()); summary[pn]={}
        for cohort in ('core','available'):
            bd=board[board.core] if cohort=='core' else board
            for k,cell in bd.groupby('k'):
                counts=cell[cell.method=='trace'][['model','rot','targets','group']]
                n=len(set(counts.model)); g=len(set(counts.group)); cases=len(counts); targets=int(counts.targets.sum())
                row_counts=(n,g,cases,targets)
                support[(cohort,int(k))]=row_counts
                assert n and g and cases and targets
                x=cell.groupby(['group','model','method'])[['mae','mse','raw_mse','var']].mean()
                z=x.mae.unstack('method').reindex(columns=METHODS); assert z.notna().all().all()
                pb=group_boot(z,weights,gs); assert np.isfinite(pb).all()
                bootpoints[(pn,cohort,k)]=pb
                for q in METHODS:
                    ss=x.xs(q,level='method'); j=METHODS.index(q)
                    lo,hi=np.quantile(pb[:,j],[.025,.975]); mean=float(z[q].mean())
                    suc=int((ss.mae<=5).sum()); q90=float(ss.mae.quantile(.90))
                    raw=float(np.sqrt(ss.raw_mse.mean())); fitted=float(np.sqrt(ss['var'].mean()))
                    result.append(dict(panel=pn,cohort=cohort,k=int(k),method=q,mae=mean,lo=lo,hi=hi,
                                q90=q90,success_5=suc,success_rate_5=suc/n,rmse=np.sqrt(ss.mse.mean()),raw_rmse=raw,fitted_rmse=fitted,
                                models=n,groups=g,rotations=cases,targets=targets,planned=universe[source]))
                for q in METHODS:
                    if q=='trace': continue
                    j=METHODS.index(q); v=z[q]-z.trace
                    a,b=np.quantile(pb[:,j]-pb[:,METHODS.index('trace')],[.025,.975]);
                    drows.append(dict(panel=pn,cohort=cohort,k=int(k),comparator=q,delta=v.mean(),lo=a,hi=b,
                                      wins=int((v>1e-10).sum()),ties=int((abs(v)<=1e-10).sum()),losses=int((v < -1e-10).sum()),models=n,groups=g,planned=universe[source]))
                    if k==4 and cohort=='core':
                        means=v.groupby('group').mean(); leave=(len(v)*v.mean()-v.groupby('group').sum())/(len(v)-v.groupby('group').size())
                        sens.append(dict(panel=pn,comparator=q,min_leave_one=float(leave.min()),max_leave_one=float(leave.max()),equal_group=float(means.mean())))
            ss=pd.DataFrame([r for r in result if r['panel']==pn and r['cohort']==cohort]);
            for q in METHODS:
                curr=ss[ss.method==q].set_index('k').mae
                for tol in (3,5,8):
                    cutoff=criteria(curr,tol)
                    pb=np.array([bootpoints[pn,cohort,k][:,METHODS.index(q)] for k in ks]); ok=np.logical_and.accumulate((pb<=tol)[::-1],axis=0)[::-1]
                    pass_rate=ok.mean(axis=1); cons=next((int(k) for k,rr in zip(ks,pass_rate) if rr>=.975),None)
                    tails.append(dict(panel=pn,cohort=cohort,method=q,tolerance=tol,first_sustained=cutoff,reweighted_975=cons,largest_k=int(max(ks))))
        summary[pn]['support']={f'{cohort}/{k}':n for (cohort,k),n in support.items()}
    a=df[(df.panel=='mteb-natural')&df.core]; b=df[(df.panel=='mteb-thin')&df.core]
    keys=['model','group','rot','k','method']; ab=a[keys+['mae']].merge(b[keys+['mae']],on=keys,validate='one_to_one',suffixes=('_n','_t')); assert len(a)==len(b)==len(ab)
    m=(ab.groupby(['group','model','k','method'])[['mae_n','mae_t']].mean()).reset_index()
    groups=sorted(el[el.panel=='mteb-natural'].group.unique()); N=len(groups)
    counts=np.random.default_rng(19427).multinomial(N,np.repeat(1/N,N),size=4000).astype(float)
    stress=[]
    for k,g in m.groupby('k'):
        z=(g.assign(delta=g.mae_t-g.mae_n).pivot(index=['group','model'],columns='method',values='delta').reindex(columns=METHODS))
        bs=group_boot(z,counts,groups); delta=z.random-z.trace; j0,j1=METHODS.index('random'),METHODS.index('trace')
        for j,q in enumerate(METHODS):
            lo,hi=np.quantile(bs[:,j],[.025,.975]); stress.append(dict(k=int(k),effect=q,delta=z[q].mean(),lo=lo,hi=hi))
        lo,hi=np.quantile(bs[:,j0]-bs[:,j1],[.025,.975]); stress.append(dict(k=int(k),effect='gain_change',delta=delta.mean(),lo=lo,hi=hi))
    return [pd.DataFrame(a) for a in (result,drows,tails,stress,sens)],summary

if __name__=='__main__':
    data=pd.read_csv(RUN/'loss.csv.gz'); eli=pd.read_csv(RUN/'eligible.csv.gz')
    raw=json.loads(Path('data/parse.json').read_text()); n={k:v['parsed_models'] for k,v in raw.items()}
    frames,support=summarize(data,eli,n)
    for df,name in zip(frames,('curve','paired','thresholds','stress','influence')): df.to_csv(OUT/f'{name}.csv',index=False)
    (OUT/'support.json').write_text(json.dumps(support,indent=2)+'\n')
    e=pd.read_csv(RUN/'exact.csv'); es=[]
    for k,g in e.groupby('k'):
        w=g.models; es.append(dict(k=int(k),mask_panels=len(g),affected_model_panels=int(w[g.gap_fraction>1e-10].sum()),model_panels=int(w.sum()),
                                   weighted_gap_pct=100*np.average(g.gap_fraction,weights=w),max_gap_pct=100*g.gap_fraction.max()))
    pd.DataFrame(es).to_csv(OUT/'exact.csv',index=False)
    meta=pd.DataFrame(json.loads((RUN/'metadata.json').read_text()));
    agg=meta.groupby(['dataset','regime']).agg(min_count=('min_obs','min'),density=('retained','mean'),
         min_overlap=('median_overlap','min'),max_overlap=('median_overlap','max'),cpu=('cpu','sum'),elapsed=('elapsed','sum'),max_rss=('peak_mib','max')).reset_index()
    agg.to_csv(OUT/'fit_summary.csv',index=False)
    print(frames[1][(frames[1].k==4)&(frames[1].cohort=='core')].to_string(index=False))
