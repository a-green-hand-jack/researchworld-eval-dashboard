#!/usr/bin/env python3
"""Generate estimand-explicit summaries and paired Monte Carlo uncertainty."""
import argparse, glob, subprocess, sys
import numpy as np, pandas as pd
from pathlib import Path

def bootstrap(x, fun, rng, draws=2000):
    x=np.asarray(x); x=x[np.isfinite(x)]
    if len(x)<10: return (np.nan,np.nan)
    out=np.array([fun(x[rng.integers(0,len(x),len(x))]) for _ in range(draws)])
    return tuple(np.quantile(out,[.025,.975]))

def own_contrast(ea,eb,va,vb,ta,tb,ids):
    aa=ea[ids]; bb=eb[ids]; ma=np.isfinite(aa); mb=np.isfinite(bb)
    success=ma.mean()-mb.mean()
    if not ma.any() or not mb.any(): return np.array([success,np.nan,np.nan,np.nan])
    return np.array([success,np.mean(aa[ma]**2)-np.mean(bb[mb]**2),np.mean(va[ids][ma])-np.mean(vb[ids][mb]),np.mean(ta[ids][ma])-np.mean(tb[ids][mb])])

def main(indir,outdir,large=None):
    files=sorted(glob.glob(f'{indir}/*.csv.gz'))
    if large:
        extra=sorted(glob.glob(f'{large}/*.csv.gz')); names={Path(f).name for f in extra}
        files=[f for f in files if Path(f).name not in names]+extra
    assert files, f'no results in {indir}'
    df=pd.concat([pd.read_csv(f) for f in files],ignore_index=True)
    keys=['graph','seed','design','rep','scenario','method']
    assert not df.duplicated(keys).any(), 'duplicate per-case key'
    # The oracle-map holdout rank was not recorded in the completed run. Retain its endpoint output but do not assess its factual predictions.
    df.loc[df.method=='oracle_map','pred_rmse']=np.nan
    out=Path(outdir); out.mkdir(exist_ok=True,parents=True); rng=np.random.default_rng(331)
    group=['graph','seed','design','scenario','method']; records=[]
    for key,g in df.groupby(group,dropna=False):
        e=g.error.dropna().to_numpy(); rec=dict(zip(group,key)); rec.update(draws=len(g),success=len(e),success_rate=len(e)/len(g),prediction_success=int(g.pred_rmse.notna().sum()),empty_exposure=int((g.status=='empty_exposure').sum()),numeric_overflow=int((g.status=='numeric_overflow').sum()),unidentified=int((g.status=='unidentified').sum()))
        n=len(g); p=len(e)/n; z=1.959963984540054; den=1+z*z/n; center=(p+z*z/(2*n))/den; half=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
        rec['success_lo']=center-half; rec['success_hi']=center+half
        if len(e):
            rec.update(bias=e.mean(),sd=e.std(ddof=1) if len(e)>1 else np.nan,rmse=np.sqrt(np.mean(e**2)),mae=np.mean(abs(e)),max_abs_error=np.max(abs(e)))
            rec['rmse_lo'],rec['rmse_hi']=bootstrap(e,lambda x:np.sqrt(np.mean(x*x)),rng)
            rec['bias_mcse']=e.std(ddof=1)/np.sqrt(len(e)) if len(e)>1 else np.nan
        for col in ['pred_rmse','V','B','B_gap','full1','full0','qmax','plain_cover','honest_cover','plain_width','honest_width']:
            rec[col]=g.loc[g.error.notna(),col].mean() if col in g else np.nan
        rec['zero_full1_draws']=int((g.full1==0).sum()); rec['zero_full0_draws']=int((g.full0==0).sum())
        for col in ('plain_cover','honest_cover'):
            vals=g[col].dropna().astype(float) if col in g else np.array([])
            rec[col+'_issued']=len(vals)
            if len(vals):
                p=np.mean(vals); n=len(vals); den=1+z*z/n; ctr=(p+z*z/(2*n))/den; hw=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
                rec[col+'_lo']=ctr-hw; rec[col+'_hi']=ctr+hw
        records.append(rec)
    pd.DataFrame(records).to_csv(out/'metrics.csv',index=False)
    pairs=[]
    for key,g in df[df.method=='linear'].groupby(['graph','seed','scenario']):
        a=g[g.design=='aligned'].set_index('rep'); b=g[g.design=='shuffled'].set_index('rep'); both=a.join(b,lsuffix='_a',rsuffix='_b'); both=both[both.error_a.notna()&both.error_b.notna()]
        row=dict(zip(['graph','seed','scenario'],key)); row['joint_success']=len(both); row['draws']=len(a)
        for col in ['V','B','B_gap']:
            x=(both[col+'_a']-both[col+'_b']).dropna().to_numpy(); row['delta_'+col]=np.mean(x) if len(x) else np.nan; row['delta_'+col+'_lo'],row['delta_'+col+'_hi']=bootstrap(x,np.mean,rng)
        x=(both.error_a**2-both.error_b**2).dropna().to_numpy(); row['delta_mse']=np.mean(x) if len(x) else np.nan; row['delta_mse_lo'],row['delta_mse_hi']=bootstrap(x,np.mean,rng)
        pairs.append(row)
    pd.DataFrame(pairs).to_csv(out/'paired_design.csv',index=False)
    comparisons=[]
    for key,g in df.groupby(['graph','seed','design','scenario']):
        reference=g[g.method=='linear'].set_index('rep')
        for method in ['diff','quadratic','boost','oracle_map','oracle_degree','HT','Hajek','SNIPE1','SNIPE3']:
            other=g[g.method==method].set_index('rep')
            if not len(other): continue
            both=reference.join(other,lsuffix='_linear',rsuffix='_other'); both=both[both.error_linear.notna()&both.error_other.notna()]
            row=dict(zip(['graph','seed','design','scenario'],key)); row.update(method=method,joint_success=len(both))
            x=(both.error_other**2-both.error_linear**2).dropna().to_numpy()
            row['delta_mse_vs_linear']=x.mean() if len(x) else np.nan
            row['delta_mse_lo'],row['delta_mse_hi']=bootstrap(x,np.mean,rng)
            p=(both.pred_rmse_other**2-both.pred_rmse_linear**2).dropna().to_numpy()
            row['delta_factual_mse_vs_linear']=p.mean() if len(p) else np.nan
            row['delta_factual_mse_lo'],row['delta_factual_mse_hi']=bootstrap(p,np.mean,rng)
            comparisons.append(row)
    pd.DataFrame(comparisons).to_csv(out/'paired_methods.csv',index=False)
    common=[]
    for key,g in df.groupby(['graph','seed','design','scenario']):
        reference=g[g.method=='linear'].set_index('rep')
        for method in ['diff','quadratic','boost','oracle_degree']:
            other=g[g.method==method].set_index('rep')
            if other.empty: continue
            both=reference.join(other,lsuffix='_linear',rsuffix='_other',how='inner')
            cols=['error_linear','error_other','pred_rmse_linear','pred_rmse_other']
            both=both.dropna(subset=cols)
            row=dict(zip(['graph','seed','design','scenario'],key)); row.update(method=method,common_valid=len(both),candidate_draws=len(other))
            for name,values in [('endpoint',(both.error_other**2-both.error_linear**2).to_numpy()),('factual',(both.pred_rmse_other**2-both.pred_rmse_linear**2).to_numpy())]:
                row['delta_'+name+'_mse']=values.mean() if len(values) else np.nan
                row['delta_'+name+'_lo'],row['delta_'+name+'_hi']=bootstrap(values,np.mean,rng)
            common.append(row)
    pd.DataFrame(common).to_csv(out/'common_support.csv',index=False)
    support=df[(df.method=='linear')&(df.scenario=='bump_plus')].copy()
    support['hidden_support']=(support.qmax<=.75)
    support.groupby(['graph','seed','design']).agg(draws=('rep','size'),support_count=('hidden_support','sum'),support_frequency=('hidden_support','mean')).reset_index().to_csv(out/'support.csv',index=False)
    sign=[]
    for key,g in df[df.scenario.isin(['bump_plus','bump_minus'])].groupby(['graph','seed','design','method']):
        a=g[g.scenario=='bump_plus'].set_index('rep'); b=g[g.scenario=='bump_minus'].set_index('rep'); x=a.join(b,lsuffix='_plus',rsuffix='_minus',how='inner')
        if x.empty: continue
        event=x.qmax_plus<=.75
        diff=(x.estimate_plus-x.estimate_minus).abs(); valid=event & diff.notna()
        row=dict(zip(['graph','seed','design','method'],key)); row.update(draws=len(x),event_count=int(event.sum()),event_frequency=event.mean(),event_joint_valid=int(valid.sum()),event_max_estimate_difference=float(diff[valid].max()) if valid.any() else np.nan,event_max_mean_outcome_difference=float((2*np.maximum(x.qmax_plus[event]-.75,0)**2).max()) if event.any() else np.nan,off_event_joint_valid=int((~event & diff.notna()).sum()),off_event_mean_abs_difference=float(diff[~event].mean()) if (~event & diff.notna()).any() else np.nan,truth_separation=.25)
        n=len(x); p=event.mean(); z=1.959963984540054; den=1+z*z/n; ctr=(p+z*z/(2*n))/den; hw=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
        row['event_lo']=ctr-hw; row['event_hi']=ctr+hw; sign.append(row)
    pd.DataFrame(sign).to_csv(out/'sign_pair.csv',index=False)
    own=[]; curves=[]
    for key,g in df[df.method=='linear'].groupby(['graph','seed','scenario']):
        a=g[g.design=='aligned'].set_index('rep'); b=g[g.design=='shuffled'].set_index('rep'); x=a.join(b,lsuffix='_a',rsuffix='_b'); n=len(x)
        ea=x.error_a.to_numpy(); eb=x.error_b.to_numpy(); va=x.V_a.to_numpy(); vb=x.V_b.to_numpy(); ta=(x.B_a.to_numpy()/2)**2; tb=(x.B_b.to_numpy()/2)**2
        def calculate(ids):
            return own_contrast(ea,eb,va,vb,ta,tb,ids)
        est=calculate(np.arange(n)); draws=np.array([calculate(rng.integers(0,n,n)) for _ in range(2000)])
        row=dict(zip(['graph','seed','scenario'],key)); row.update(draws=n,success_aligned=int(np.isfinite(ea).sum()),success_shuffled=int(np.isfinite(eb).sum()),joint_success=int((np.isfinite(ea)&np.isfinite(eb)).sum()))
        for j,name in enumerate(['success','mse','U','T2']):
            row['delta_'+name]=est[j]; row['delta_'+name+'_lo'],row['delta_'+name+'_hi']=np.nanquantile(draws[:,j],[.025,.975])
        own.append(row)
        for r in [0,.25,.5,1,2,4]:
            v=draws[:,2]+r*r*draws[:,3]; lo,hi=np.nanquantile(v,[.025,.975]); c=dict(zip(['graph','seed','scenario'],key)); c.update(r=r,delta_normalized_worst_mse=est[2]+r*r*est[3],lo=lo,hi=hi,draws=n,success_aligned=row['success_aligned'],success_shuffled=row['success_shuffled']); curves.append(c)
    pd.DataFrame(own).to_csv(out/'own_design.csv',index=False)
    pd.DataFrame(curves).to_csv(out/'sensitivity.csv',index=False)
    cmd=[sys.executable,str(Path(__file__).with_name('enrich_success.py')),'--input',indir,'--file',str(out/'own_design.csv')]
    if large: cmd.extend(['--large',large])
    subprocess.run(cmd,check=True)
    # No cross-seed pooling: graph seeds are independent graph instances, not additional assignment draws on one fixed graph.
    print('read',len(files),'graph instances;',len(df),'estimator records')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',default='primary'); p.add_argument('--large',default=None); p.add_argument('--output',default='summary'); a=p.parse_args(); main(a.input,a.output,a.large)
