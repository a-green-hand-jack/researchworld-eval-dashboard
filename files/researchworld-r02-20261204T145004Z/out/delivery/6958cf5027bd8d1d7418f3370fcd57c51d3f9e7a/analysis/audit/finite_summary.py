"""Paired replicate-level precision planning and inference for C2 finite-split runs."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t as student
from scipy.stats import norm
from .common import LEVELS, POLICIES, jsonl, write_json, weights
from .factorial import CONFIG,SCORES

SC=(len(LEVELS),len(POLICIES),len(SCORES),4)
FOCAL_MODES=('deficit','coverage_tight','coverage_diffuse','volume')
# Separate simultaneous families requested in the revised Outline.
# Balanced: 2 dims x (4 normalization + 2 interaction contrasts) x 4 endpoints.
# Rare: 2 dims x 4 adaptive-score calibration contrasts x 4 endpoints.
K_BALANCED=48
K_RARE=32
PLAN_Q=3.3


def fit_arrays(path,p):
    f=pd.read_parquet(path); f['score']=pd.Categorical(f['score'],SCORES,ordered=True)
    f['policy']=pd.Categorical(f['policy'],POLICIES,ordered=True)
    f=f.sort_values(['rep','level','policy','score','context'])
    R=f.rep.nunique()
    if len(f)!=R*np.prod(SC) or not np.array_equal(f.rep.unique(),np.arange(R)):
        raise AssertionError('Missing paired replicate entries')
    def ar(name): return f[name].to_numpy().reshape((R,*SC))
    c=ar('context_hits')/ar('test_n'); v=ar('volume')
    ct,cd=c[...,:2].mean(axis=-1),c[...,2:].mean(axis=-1)
    vs=v@weights(p)
    deficit=np.maximum(0.,np.asarray(LEVELS)[None,:,None,None]/100-np.minimum(ct,cd))
    # Results retain fixed-stratum outcome tests; weighted deployment is not a single binomial denominator.
    data=dict(coverage=c@weights(p),coverage_tight=ct,coverage_diffuse=cd,deficit=deficit,volume=vs,
              volume_tight=v[...,:2].mean(axis=-1),volume_diffuse=v[...,2:].mean(axis=-1),
              coverage_interior=c[...,::2]@np.array([1-p,p]),coverage_face=c[...,1::2]@np.array([1-p,p]),
              ties_tight=ar('cutoff_ties')[...,0],ties_diffuse=ar('cutoff_ties')[...,2],
              fallback_tight=ar('rank_fallback')[...,0],fallback_diffuse=ar('rank_fallback')[...,2],
              saturated_tight=(ar('score_saturated')[...,:2]).any(axis=-1),
              saturated_diffuse=(ar('score_saturated')[...,2:]).any(axis=-1),
              ncal_tight=ar('n_cal_context')[...,:2].sum(axis=-1),ncal_diffuse=ar('n_cal_context')[...,2:].sum(axis=-1))
    for h in range(4):
        data[f'coverage_context_{h}']=c[...,h]
        data[f'volume_context_{h}']=v[...,h]
    fits=[]
    for name in ['kappa_tight','kappa_diffuse','kappa_common','kappa_tight_bound','kappa_diffuse_bound','kappa_common_bound',
                 'train_mean_loglik_aware','train_mean_loglik_common']:
        vals=ar(name)[:,0,0,0,0].astype(float)
        fits.append(dict(metric=name,**mean_ci(vals),sd=float(vals.std(ddof=1)),q05_q50_q95=np.quantile(vals,[.05,.5,.95]).tolist()))
    return data,fits


def metric(data,level,pol,sc,m): return data[m][:,LEVELS.index(level),POLICIES.index(pol),SCORES.index(sc)]


def same_fit_contrasts():
    return [(f'{f}_{sc}',f'{f}_raw') for f in ('aware','common') for sc in ('peak','hpd')]


def contrast_arrays(data):
    """All signed operations are first minus second; a negative deficit is an improvement."""
    for m in (*FOCAL_MODES,'coverage','volume_tight','volume_diffuse'):
        for sc,base in same_fit_contrasts():
            a=metric(data,90,'pooled',sc,m); b=metric(data,90,'pooled',base,m)
            yield ('normalize_pooled',sc,base,m,a-b)
        for suffix in ('peak','hpd'):
            diffs=[metric(data,90,'pooled',f'{f}_{suffix}',m)-metric(data,90,'pooled',f'{f}_raw',m) for f in ('aware','common')]
            yield ('interaction_aware_minus_common',suffix,'raw',m,diffs[0]-diffs[1])
        for sc,_ in same_fit_contrasts():
            a=metric(data,90,'pooled',sc,m); b=metric(data,90,'group',sc,m)
            yield ('pooled_minus_group',sc,sc,m,a-b)
        for sc in ('tv','hellinger','scaled_tv'):
            a=metric(data,90,'pooled',sc,m); b=metric(data,90,'pooled','aware_hpd',m)
            yield ('point_vs_hpd_pooled',sc,'aware_hpd',m,a-b)


def mean_ci(a,k=1):
    n=len(a); q=student.ppf(1-.05/(2*k),n-1); mean=float(a.mean()); half=float(q*a.std(ddof=1)/np.sqrt(n))
    return dict(estimate=mean,lo=mean-half,hi=mean+half,halfwidth=half,n_reps=n)


def wilson(a):
    n=len(a); z=norm.ppf(.975); m=float(a.mean()); adj=1+z*z/n; mid=(m+z*z/(2*n))/adj
    d=z*np.sqrt(m*(1-m)/n+z*z/(4*n*n))/adj
    return dict(estimate=m,lo=max(0.,mid-d),hi=min(1.,mid+d),halfwidth=d,n_reps=n)


def export_cell(cell):
    """Keep the calibration budget distinct from the interval's replicate denominator."""
    meta=cell.copy()
    meta['n_cal']=meta.pop('n')
    return meta


def oracle_key(cell):
    return f"d{cell['D']}-r{cell['ratio']}-p{int(cell['p']*100):02d}"


def plan(conf,pilot,oracle_sizes,out):
    count={}
    for cell in conf['cells']:
        a,_=fit_arrays(pilot/f"cell-{cell['id']:02d}.parquet",cell['p'])
        margin=.05*oracle_sizes[oracle_key(cell)]
        goals={'deficit':.015 if cell['p']==.05 else .01,'coverage_tight':.015 if cell['p']==.05 else .01,
               'coverage_diffuse':.015 if cell['p']==.05 else .01,'volume':margin/2}
        balanced_focal=cell['ratio']==4 and cell['p']==.5 and cell['n']==1000
        rows=[]
        for key,first,second,m,ar in contrast_arrays(a):
            if m not in goals or key=='point_vs_hpd_pooled': continue
            sd=ar.std(ddof=1)
            h=.006 if balanced_focal and key=='normalize_pooled' and m.startswith('coverage_') else goals[m]
            rows.append(dict(contrast=key,first=first,second=second,metric=m,sd=sd,goal=h,raw_n=math.ceil((PLAN_Q*sd/h)**2)))
        g=metric(a,90,'group','tv','fallback_diffuse'); sd=np.std(g,ddof=1)
        rows.append(dict(contrast='group',first='tv',second=None,metric='fallback_diffuse',sd=sd,goal=.05,raw_n=math.ceil((PLAN_Q*sd/.05)**2)))
        minimum=max(r['raw_n'] for r in rows); step=conf['reps_step']
        final=min(conf['max_reps'],max(conf['min_reps'],math.ceil(minimum/step)*step))
        count[str(cell['id'])]=dict(**cell,oracle_size_pilot=oracle_sizes[oracle_key(cell)],practical_volume_margin=margin,
                                   raw_reps=minimum,final_reps=final,planned_from=rows)
    write_json(out,count)


def analyze(conf,source,planning,out):
    rows=[]; contrasts=[]; all_fits=[]
    for cell in conf['cells']:
        id_=cell['id']; a,fit=fit_arrays(source/f'cell-{id_:02d}.parquet',cell['p']); prep=planning[str(id_)]
        meta=export_cell(cell)
        all_fits.extend([meta | r for r in fit])
        for key,ar in a.items():
            for l,level in enumerate(LEVELS):
                for j,pol in enumerate(POLICIES):
                    for s,score in enumerate(SCORES):
                        x=ar[:,l,j,s]; summary=wilson(x) if key.startswith(('fallback_','saturated_')) else mean_ci(x)
                        rows.append(meta | dict(level=level,policy=pol,score=score,metric=key,**summary,sd=float(x.std(ddof=1)),
                                                q05_q50_q95=np.quantile(x.astype(float),[.05,.5,.95]).tolist()))
        for key,first,second,m,ar in contrast_arrays(a):
            focal = bool(m in FOCAL_MODES and cell['ratio']==4 and (
                ((key.startswith('normalize') or key.startswith('interaction')) and cell['n']==1000 and cell['p']==.5) or
                (key=='pooled_minus_group' and cell['n']==200 and cell['p']==.05)))
            family_k=(K_BALANCED if cell['p']==.5 else K_RARE) if focal else 1
            interval=mean_ci(ar,family_k)
            equiv_coverage=bool(focal and cell['p']==.5 and key=='normalize_pooled' and m.startswith('coverage_'))
            margin=prep['practical_volume_margin'] if m.startswith('volume') else .01 if equiv_coverage else None
            goal=(margin/2 if m.startswith('volume') else .006 if equiv_coverage else .015 if cell['p']==.05 else .01)
            contrasts.append(meta | dict(level=90,contrast=key,first=first,second=second,metric=m,**interval,sd=float(ar.std(ddof=1)),
                                         simultaneous_focal=focal,family_k=family_k,band=margin,planning_goal=goal,
                                         meets_precision=bool(interval['halfwidth']<=goal),
                                         within_material_band=bool(interval['lo']>=-margin and interval['hi']<=margin) if margin else None))
    jsonl(out/'means.jsonl',rows); jsonl(out/'paired.jsonl',contrasts); jsonl(out/'fit_diagnostics.jsonl',all_fits)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--config',default=CONFIG,type=Path); p.add_argument('--plan',action='store_true'); p.add_argument('--sizes',type=Path,required=True)
    a=p.parse_args(); conf=json.loads(a.config.read_text()); sizes=json.loads(a.sizes.read_text())
    if a.plan: plan(conf,a.source,sizes,a.out)
    else: analyze(conf,a.source,sizes,a.out)


if __name__=='__main__':
    main()
