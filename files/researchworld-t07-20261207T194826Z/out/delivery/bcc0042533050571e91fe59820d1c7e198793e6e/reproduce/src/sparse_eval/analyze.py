"""Score the exact frozen ledger and export per-task, macro and mechanism intervals."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from collections import defaultdict

import numpy as np

from .data import ROOT, DEV
from .metrics import rank_summary, t_bound, rmse_bound
from .run import jsondump, load_config
from .verify import load_fold, verify

RANK = ('pair_loss','near_loss','far_loss','spearman','kendall')
SCORE = ('mae','mse','bias','outside_pct','clip_mae')
BIAS_PARTS = ('var_pp2','corrected_bias2_pp2','mse_pp2','mean_signed_error_pp')


def table(rows, path):
    if not rows:
        raise RuntimeError(f'avoid empty artifact {path}')
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
        w.writeheader(); w.writerows(rows)


def safe_mean(values,axis=0):
    z=np.stack(values,axis=axis)
    den=np.isfinite(z).sum(axis=axis)
    return np.divide(np.nansum(z,axis=axis),den,out=np.full(den.shape,np.nan),where=den>0)


def specs(arms):
    arms=set(arms)
    base=dict(primary=('aipw_equation','strat_crossfit'),
              stratification_raw=('srs','strat_mean'),
              fixed_auxiliary=('strat_mean','fixed_mean_diff'),
              focal_vs_fixed=('fixed_mean_diff','strat_crossfit'),
              stratification_tuned_workflow=('uniform_crossfit','strat_crossfit'),
              focal_vs_anchor=('anchor_weighted','strat_crossfit'),
              focal_vs_gpirt=('gp_irt','strat_crossfit'),
              focal_vs_upstream_aipw=('aipw_upstream_code','strat_crossfit'),
              focal_vs_srs=('srs','strat_crossfit'),
              gpirt_vs_pirt=('p_irt','gp_irt'),
              gpirt_vs_aipw=('aipw_equation','gp_irt'))
    for t in ('','_adaptive'):
        base.update({
            'correction'+t:('same_panel_reuse_half'+t,'strat_crossfit'+t),
            'fit_rule'+t:('same_panel_reuse_all'+t,'same_panel_reuse_half'+t),
            'net_matched'+t:('same_panel_reuse_all'+t,'strat_crossfit'+t),
            'reciprocal_vs_one_way'+t:('one_way_audit'+t,'strat_crossfit'+t)})
    base.update(stratification_matched=('uniform_crossfit_matched','strat_crossfit'),
                four_way_change=('strat_crossfit','strat_crossfit_four'))
    return {key:(a,b) for key,(a,b) in base.items() if a in arms and b in arms}


def score_data(pred,counts,N):
    e=100*(pred-counts[None,:,None]/N)
    return dict(mae=abs(e),mse=e**2,bias=e,outside_pct=100*((pred<0)|(pred>1)),
                clip_mae=100*abs(np.clip(pred,0.,1.)-counts[None,:,None]/N)),e


def observed_fold(work,panel,b,f,k):
    d,a,z=load_fold(work,panel,b,f)
    pred=z[f'pred_{k}']; names=tuple(z[f'arms_{k}']); N=int(z['n_items']); C=z['truth_counts']; z.close()
    D,e=score_data(pred,C,N)
    ranks={}
    support={}
    for j,arm in enumerate(names):
        rr=rank_summary(pred[:,:,j],C,N)
        ranks[arm]={key:rr[key] for key in RANK}
        support[arm]=dict(
            n_targets=len(C), n_replays=len(pred), n_pairs=rr['n_pairs'], n_eligible=rr['n_eligible'],
            n_truth_ties=rr['n_truth_ties'], n_near=rr['n_near'],n_far=rr['n_far'],
            n_prediction_ties_over_replays=int(rr['n_prediction_ties'].sum()),n_reversals_over_replays=int(rr['n_reversals'].sum()),
            n_defined_spearman=int(np.isfinite(rr['spearman']).sum()),n_defined_kendall=int(np.isfinite(rr['kendall']).sum()),
            undefined_truth_reason=('fewer_than_two_targets' if len(C)<2 else 'constant_truth') if not rr['n_eligible'] else '',
            n_prediction_constant_on_truth_varying=int((~np.isfinite(rr['kendall'])).sum()) if rr['n_eligible'] else 0,
            n_outside=int(np.count_nonzero((pred[:,:,j]<0)|(pred[:,:,j]>1))), n_scores=len(pred)*len(C))
    scores={arm:{key:D[key][:,:,j].sum(axis=1)/len(C) for key in SCORE} for j,arm in enumerate(names)}
    var=e.var(axis=0,ddof=1)
    bias=e.mean(axis=0)
    parts=np.stack([var,bias**2-var/len(pred),(e**2).mean(axis=0),bias])
    if not np.allclose(parts[0]+parts[1],parts[2],rtol=0,atol=1e-10):
        raise AssertionError('per-row MSE decomposition identity')
    decomposition=[dict(arm=arm,**dict(zip(BIAS_PARTS,parts[:,:,j].mean(axis=1),strict=True))) for j,arm in enumerate(names)]
    contrast={}
    for cid,(a0,a1) in specs(names).items():
        by_rank={}
        for field in RANK:
            d0,d1 = ranks[a0][field],ranks[a1][field]
            # Positive is improvement: lower loss or higher correlation for second arm.
            sgn = -1 if field in ('spearman','kendall') else 1
            by_rank[field]=sgn*(d0-d1)
        contrast[cid]=dict(**by_rank, **{m:scores[a0][m]-scores[a1][m] for m in SCORE},
                           rmse=np.column_stack((scores[a0]['mse'],scores[a1]['mse'])))
    mech={}
    for suf in ('','_adaptive'):
        a0,a1='one_way_audit'+suf,'reverse_audit'+suf
        if a0 in names:
            l,r=e[:,:,names.index(a0)],e[:,:,names.index(a1)]
            sym=e[:,:,names.index('strat_crossfit'+suf)]
            if not np.allclose((l+r)/2,sym,atol=2e-11,rtol=0):
                raise AssertionError('symmetrized errors disagree')
            gain=(l-r)**2/4
            if not np.allclose((l*l+r*r)/2-sym**2,gain,atol=1e-9,rtol=0):
                raise AssertionError('symmetrization MSE identity')
            cov=(l-l.mean(axis=0))*(r-r.mean(axis=0))
            audit_var=l.var(axis=0,ddof=1); reverse_var=r.var(axis=0,ddof=1)
            mech[suf or 'tuned']=dict(covariance_pp2=float(cov.sum(axis=0).mean()/(len(l)-1)),
                directional_avg_variance_pp2=float((audit_var+reverse_var).mean()/2),
                reciprocal_mse_gain_vs_mean_directions=gain.mean(axis=1))
    return scores,ranks,contrast,len(C),N,support,decomposition,mech,a


def agg_methods(folds,keys,*,field_names,weights=None):
    if weights is None:
        return {k:{ep:safe_mean([v[k][ep] for v in folds]) for ep in field_names} for k in keys}
    return {k:{ep:np.average([v[k][ep] for v in folds],axis=0,weights=weights) for ep in field_names} for k in keys}


def task(work,panel,b,k,foldids):
    metrics= [observed_fold(work,panel,b,f,k) for f in foldids]
    sr,rk,co,n,items,sup,bc,mech,aud=zip(*metrics)
    assert len(set(items))==1
    arms=tuple(sr[0])
    cx=tuple(co[0])
    byarm = agg_methods(sr,arms,field_names=SCORE,weights=n)
    byrank = agg_methods(rk,arms,field_names=RANK)
    cscore=agg_methods(co,cx,field_names=SCORE+('rmse',),weights=n)
    crank=agg_methods(co,cx,field_names=RANK)
    var = {arm:{name:float(np.average([r[i][name] for r in bc],weights=n)) for name in BIAS_PARTS} for i,arm in enumerate(arms)}
    mdiag={}
    for dkey in mech[0]:
        mdiag[dkey]={
            key:np.average([g[dkey][key] for g in mech],axis=0,weights=n) for key in mech[0][dkey]}
    return dict(methods={arm:dict(**byarm[arm],**byrank[arm]) for arm in arms},
                contrasts={c:dict(**cscore[c],**crank[c]) for c in cx},
                support=[dict(fold=f,arm=arm,**x[arm]) for f,x in zip(foldids,sup) for arm in arms],
                paired_support=[dict(fold=f,contrast=c,endpoint=ep,defined_replays=int(np.isfinite(z[c][ep]).sum()),total_replays=len(z[c][ep]))
                    for f,z in zip(foldids,co) for c in cx for ep in RANK],
                n_rows=sum(n),n_folds=len(n),n_items=items[0], bias_parts=var, mechanism=mdiag,
                arms=arms, settings=[dict(fold=f,alpha=a['selected']['focal'][str(k)][0]['alpha'],
                    lam=a['selected']['focal'][str(k)][0]['lam'],adaptive_alpha=a['selected']['focal'][str(k)][0]['adaptive_alpha'],
                    uniform_alpha=a['selected']['focal'][str(k)][1]['alpha'],uniform_lam=a['selected']['focal'][str(k)][1]['lam'],
                    g_pirt_weight_anchor=a['irt_mix']['weight_anchor'][str(k)],
                    anchor_zero_weight=a['selected'][f'anchor_{k}']['n_zero_weight'],
                    **{v:a['abilities'][str(k)][v] for v in ('bfgs_other_exit','small_gradient_retained','used_bounded_retry','failed_ability')})
                    for f,a in zip(foldids,aud)])


def macro(tasks):
    arms=tasks[0]['arms']
    cx=tuple(tasks[0]['contrasts'])
    methods=agg_methods([a['methods'] for a in tasks],arms,field_names=SCORE+RANK)
    contrasts=agg_methods([a['contrasts'] for a in tasks],cx,field_names=SCORE+RANK+('rmse',))
    bias={arm:{n:float(np.mean([v['bias_parts'][arm][n] for v in tasks])) for n in BIAS_PARTS} for arm in arms}
    mech={k:{n:np.mean([v['mechanism'][k][n] for v in tasks],axis=0) for n in tasks[0]['mechanism'][k]} for k in tasks[0]['mechanism']}
    return dict(methods=methods,contrasts=contrasts,n_rows=sum(v['n_rows'] for v in tasks),n_folds=sum(v['n_folds'] for v in tasks),
                n_items=None,bias_parts=bias,mechanism=mech,arms=arms)


def paired_rmse(mse,level):
    # Nonlinear contrast sqrt(mean square1) - sqrt(mean square2); paired delta-method interval.
    means=mse.mean(axis=0)
    root=np.sqrt(means)
    if np.any(root==0):
        return t_bound(np.sqrt(mse[:,0])-np.sqrt(mse[:,1]),level)
    z=(mse[:,0]-means[0])/(2*root[0])-(mse[:,1]-means[1])/(2*root[1])
    return t_bound(z+root[0]-root[1],level)


def report(work,out,panels=None):
    spec,cfg=load_config('publisher_openllm')
    chosen=list(spec['benchmarks']) if not panels else panels
    summary=[]; contrast=[]; support=[]; paired_support=[]; tuning=[]; bias=[]; mech=[]; geom=[]
    primary_replays={}
    for panel in chosen:
        for k in spec['budgets'][panel]:
            print(f'Aggregation {panel} k={k}',flush=True)
            by={b:task(work,panel,b,k,spec['folds'][panel]) for b in spec['benchmarks'][panel]}
            for b,a in by.items():
                key=dict(panel=panel,benchmark=b,k=k)
                support.extend(dict(**key,**q) for q in a['support'])
                paired_support.extend(dict(**key,**q) for q in a['paired_support'])
                tuning.extend(dict(**key,**q) for q in a['settings'])
                geom.append(dict(**key,n_items=a['n_items'],n_rows=a['n_rows'],n_folds=a['n_folds'],query_fraction=k/a['n_items'],
                                 development_reused=panel=='row_helm' and b in DEV))
            extra={'macro':macro(list(by.values()))}
            if panel=='row_helm':
                extra.update(macro_unpiloted=macro([v for b,v in by.items() if b not in DEV]),
                             macro_development_reused=macro([v for b,v in by.items() if b in DEV]))
            for b,a in {**by,**extra}.items():
                key=dict(panel=panel,benchmark=b,k=k,n_rows=a['n_rows'],n_folds=a['n_folds'])
                for arm,measure in a['methods'].items():
                    summary.extend(dict(**key,arm=arm,endpoint=m,**t_bound(v)) for m,v in measure.items())
                    summary.append(dict(**key,arm=arm,endpoint='rmse',**rmse_bound(measure['mse'])))
                cx=specs(a['arms'])
                for name,measure in a['contrasts'].items():
                    c0,c1=cx[name]
                    for endpoint,z in measure.items():
                        for lev in spec['paired_levels']:
                            pol=(-1 if endpoint in ('spearman','kendall') else 1)
                            interval=paired_rmse(z,lev) if endpoint=='rmse' else t_bound(z,lev)
                            contrast.append(dict(**key,contrast=name,first_arm=c0,second_arm=c1,
                                                 endpoint=endpoint,sign_multiplier=pol,**interval))
                    if panel=='publisher_openllm' and k==50 and b=='macro':
                        for ep in ('mae','pair_loss','mse'):
                            primary_replays[f'{name}__{ep}']=measure[ep]
                bias.extend(dict(**key,arm=arm,**meas) for arm,meas in a['bias_parts'].items())
                for mode, diag in a['mechanism'].items():
                    d2=dict(diag)
                    s=d2.pop('reciprocal_mse_gain_vs_mean_directions')
                    mech.append(dict(**key,mode=mode,**d2,**{f'sym_mse_gain_{z}':v for z,v in t_bound(s).items()}))
    out.mkdir(parents=True,exist_ok=True)
    for rows,name in [(summary,'metrics'),(contrast,'contrasts'),(support,'rank_support'),(paired_support,'paired_rank_support'),(tuning,'settings'),
                      (bias,'bias_variance'),(geom,'geometry')]:
        table(rows,out/(name+'.csv'))
    if mech:
        table(mech,out/'directional_diagnostics.csv')
    if primary_replays:
        np.savez_compressed(out/'primary_bundle_contrasts.npz',**primary_replays)
    jsondump(dict(configuration_sha256=cfg,panels=chosen,definitions=str(ROOT/'design/ESTIMANDS.md').split('/design/')[1],
        metrics_rows=len(summary),contrasts_rows=len(contrast),rank_support_rows=len(support),settings_rows=len(tuning)),out/'summary_receipt.json')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--data',type=Path)
    p.add_argument('--panels',nargs='+')
    a=p.parse_args()
    verify(a.work,a.data,panels=a.panels,slow=False)
    report(a.work,a.out,a.panels)

if __name__=='__main__':
    main()
