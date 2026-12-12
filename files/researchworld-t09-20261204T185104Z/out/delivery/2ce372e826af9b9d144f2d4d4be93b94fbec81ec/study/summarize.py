"""Package raw runs and compute checkable Monte Carlo summaries (no graph bootstrap)."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

CASE_KEYS=['kind','n_target','d_target','design','mech','gamma','rho','method']
DES_KEYS=['kind','n_target','d_target','design']
GRAPH_KEYS=['graph_seed','rep']


def pack(root,suite):
    directory=root/suite
    path=directory/'run.json'
    if not path.exists():
        raise FileNotFoundError(f'Missing completed-run manifest: {path}')
    meta=json.loads(path.read_text())
    stems=['_'.join(map(str,t)) for t in meta['specs']]
    for key in ('cases','support','graphs'):
        dest=directory/f'{key}.parquet'
        if not all((directory/f'{stem}.{key}.csv.gz').exists() for stem in stems) and dest.exists():
            continue
        records=[]
        for stem in stems:
            x=pd.read_csv(directory/f'{stem}.{key}.csv.gz',float_precision='round_trip',keep_default_na=False,na_values=[''])
            if key in ('cases','support'):
                idx=['design','rep'] + (['mech','gamma','rho','method'] if key=='cases' else [])
                assert not x.duplicated(idx).any()
                assert x.groupby('design').rep.nunique().eq(meta['reps']).all()
            records.append(x)
        pd.concat(records,ignore_index=True).to_parquet(dest,index=False,compression='zstd')


def with_errors(x):
    return x.assign(err=x.estimate-x.tau, sq=(x.estimate-x.tau)**2)


def stderr_fixed(x,col):
    """Independent draws within each fixed graph; stratification avoids sampling graphs."""
    s=x.groupby('graph_seed')[col].agg(['size','var'])
    if not len(s) or s['var'].isna().any():
        return np.nan
    return np.sqrt(np.sum(s['size']*s['var']))/s['size'].sum()


def moments(x):
    out=dict(draws=len(x),available=x.estimate.notna().sum())
    x=x.dropna(subset='estimate')
    if not len(x):
        return out
    rmse=np.sqrt(x.sq.mean())
    bias=x.err.mean(); bias_se=stderr_fixed(x,'err'); sqse=stderr_fixed(x,'sq')
    out.update(bias=bias, bias_se=bias_se, rmse=rmse, rmse_lo=np.sqrt(max(0.,rmse**2-1.96*sqse)) if np.isfinite(sqse) else np.nan,
               rmse_hi=np.sqrt(rmse**2+1.96*sqse), mae=x.err.abs().mean(), sd=x.err.std(ddof=0), median_abs=x.err.abs().median(),
               max_abs=x.err.abs().max())
    if 'cbias' in x and x.cbias.notna().all():
        out.update(oracle_bias=x.cbias.mean(), oracle_bias_sq=x.cbias.mean()**2,
                   oracle_design_var=x.cbias.var(ddof=0), oracle_noise=x.cvar.mean(),
                   oracle_rmse=np.sqrt((x.cbias**2+x.cvar).mean()))
    for col in ('pred_mse','amp','half','covered'):
        if col in x and x[col].notna().any():
            y=x.dropna(subset=col).copy()
            y[col]=y[col].astype(float)
            out[col]=y[col].mean()
            if col=='pred_mse':
                se=stderr_fixed(y,col)
                out['pred_rmse']=np.sqrt(out[col])
                out['pred_rmse_lo']=np.sqrt(max(0.,out[col]-1.96*se)) if np.isfinite(se) else np.nan
                out['pred_rmse_hi']=np.sqrt(out[col]+1.96*se)
            if col in ('amp','half'):
                out[f'median_{col}']=y[col].median()
    return out


def summary(x,keys=CASE_KEYS):
    y=with_errors(x)
    return pd.DataFrame([dict(zip(keys,key),**moments(g)) for key,g in y.groupby(keys,sort=True)])


def exposure_summary(x):
    x=x.assign(both_full=(x.full_plus>0)&(x.full_minus>0), both_relaxed=(x.relaxed_plus>0)&(x.relaxed_minus>0),
               tail_seen=x.tail_count>0)
    cols=['both_full','both_relaxed','tail_seen','tail_count']+[c for c in ('s_sd','z_mean') if c in x]
    return x.groupby(DES_KEYS)[cols].mean().reset_index()


def paired(x):
    data=with_errors(x)
    rows=[]
    gen=np.random.default_rng(227132)
    for cell, g in data.groupby(['kind','n_target','d_target','mech','gamma','rho'],sort=True):
        kind,n,d,mech,gamma,rho=cell
        if (kind=='regular' and mech in ('linear','cubic','tail')) or (kind in ('snap','stanford','sbm') and mech in ('linear','cubic','tail','mixed','twohop')):
            for am,ad,bm,bd in [('cubic','individual','linear','individual'),
                                ('cubic','aligned','cubic','individual'),
                                ('cubic','aligned','cubic','shuffled'),
                                ('linear','aligned','linear','shuffled'),
                                ('rich2','individual','rich1','individual')]:
                a=g[(g.method==am)&(g.design==ad)].set_index(GRAPH_KEYS).sq
                b=g[(g.method==bm)&(g.design==bd)].set_index(GRAPH_KEYS).sq
                z=pd.concat([a.rename('a'),b.rename('b')],axis=1).dropna()
                if len(z)==0:
                    continue
                ar=z[['a','b']].to_numpy()
                delta=np.sqrt(ar[:,0].mean())-np.sqrt(ar[:,1].mean())
                sums=np.zeros((2000,2))
                for _,block in z.groupby(level='graph_seed'):
                    u=block[['a','b']].to_numpy()
                    ix=gen.integers(0,len(u),size=(len(sums),len(u)))
                    sums+=u[ix,:].sum(axis=1)
                sims=np.diff(np.sqrt(sums/len(z)),axis=1).ravel()*-1
                lo,hi=np.quantile(sims,[.025,.975])
                rows.append(dict(kind=kind,n_target=n,d_target=d,mech=mech,gamma=gamma,rho=rho,
                                 a_method=am,a_design=ad,b_method=bm,b_design=bd,paired=len(z),delta=delta,lo=lo,hi=hi))
    return pd.DataFrame(rows)


def selection(raw):
    ms=['linear','quadratic','cubic','rich1','boost']
    x=raw[raw.method.isin(ms)].copy()
    ids=[k for k in CASE_KEYS if k!='method']+GRAPH_KEYS
    has=x.dropna(subset=['pred_mse','estimate'])
    eligible=has.groupby(ids).method.transform('nunique').eq(len(ms))
    complete=has[eligible]
    champ=complete.loc[complete.groupby(ids).pred_mse.idxmin()].copy()
    counts=champ.groupby([*ids[:-2],'method']).size().rename('wins').reset_index()
    champ['method']='prediction_pick'
    return summary(champ),counts


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--root',default='results')
    cli.add_argument('--skip-pack',action='store_true')
    args=cli.parse_args()
    root=Path(args.root)
    out=root/'derived'; out.mkdir(exist_ok=True)
    for suite in ('main','flex','stress','ensemble','challenge'):
        if suite not in ('ensemble','challenge') and not args.skip_pack:
            pack(root,suite)
        p=root/suite
        raw=(pd.read_csv(root/'bound/challenge.csv.gz',keep_default_na=False,na_values=[''],float_precision='round_trip')
             if suite=='challenge' else pd.read_parquet(p/'cases.parquet'))
        summary(raw).to_csv(out/f'{suite}_summary.csv',index=False)
        if suite!='challenge':
            exposure_summary(pd.read_parquet(p/'support.parquet')).to_csv(out/f'{suite}_support.csv',index=False)
        if suite=='main':
            paired(raw).to_csv(out/'paired_rmse.csv',index=False)
        if suite=='flex':
            sel,counts=selection(raw)
            sel.to_csv(out/'selection_summary.csv',index=False)
            counts.to_csv(out/'selection_counts.csv',index=False)


if __name__=='__main__':
    main()
