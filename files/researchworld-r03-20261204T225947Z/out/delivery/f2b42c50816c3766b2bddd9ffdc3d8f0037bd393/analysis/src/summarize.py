"""Build paired estimates, conditional cluster intervals, and plot-ready artifacts from fit traces."""
import argparse
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from design import SEEDS, tail_mean

POINTS = 100.
B = 5000
KEY = ['dataset','protocol','regime','policy','decoder','k']
CASE = ['seed','row','family','rotation']
STATS = ['sum_ae','sum_se','empty_sum_ae','empty_sum_se','n_targets','n_returned','unseen_count',
         'support_sum_attempted','support_n_attempted','support_sum_returned','support_n_returned','unknown_target_count']
RNG = 7919


def write(df, root, name):
    df.to_csv(root/f'{name}.csv',index=False,float_format='%.10g')


def avg(a, axis=None):
    # Suppress only all-empty-slice warnings: no truth is carried as NaN, not zero.
    n = np.sum(np.isfinite(a),axis=axis)
    z = np.nansum(a,axis=axis)
    return np.divide(z,n,out=np.full(np.shape(z),np.nan),where=n>0)


def index_draws(n):
    return np.random.default_rng(RNG).integers(n,size=(B,n))


def ci(v):
    return tuple(np.nanpercentile(v,[2.5,97.5])) if np.isfinite(v).any() else (np.nan,np.nan)


def practical(lo,hi):
    if not np.isfinite(lo+hi): return 'not_estimable'
    if lo>1: return 'material_positive'
    if hi< -1: return 'material_negative'
    if lo>=-1 and hi<=1: return 'within_practical_margin'
    if lo>0: return 'positive_magnitude_unresolved'
    if hi<0: return 'negative_magnitude_unresolved'
    return 'unresolved'


def tail(v,ids=None):
    if ids is None:
        return tail_mean(v[np.isfinite(v)])
    arr = v[ids]
    if np.isfinite(arr).all():
        return tail_mean(arr,axis=1)
    return np.array([tail_mean(x[np.isfinite(x)]) for x in arr])


def normalize(df):
    df = df.copy()
    nt = df.n_targets.where(df.n_targets.gt(0))
    df['mae'] = POINTS * df.sum_ae / nt
    df['empty_mae'] = POINTS * df.empty_sum_ae / nt
    df['mse'] = POINTS**2 * df.sum_se / nt
    return df


def by_family(df,cols):
    # Draw repeats already collapsed. Rotation and seed each get equal weight when a row is evaluable.
    each_seed = df.groupby(['seed','family','row'],sort=False)[cols].mean()
    row = each_seed.groupby(['family','row'],sort=False)[cols].mean()
    return row.groupby('family',sort=True)[cols].mean(), each_seed


def rows_summary(df):
    df = normalize(df)
    groups, sb = by_family(df,['mae','empty_mae','mse'])
    fm = groups.dropna(subset=['mae'])
    if not len(fm):
        vals = [np.nan]*10
    else:
        ix = index_draws(len(fm))
        ma = fm.mae.to_numpy()
        ms = fm.mse.to_numpy()
        vals = [np.mean(ma),*ci(ma[ix].mean(axis=1)),tail(ma),*ci(tail(ma,ix)),
                np.sqrt(np.mean(ms)),*ci(np.sqrt(ms[ix].mean(axis=1))),fm.empty_mae.mean()]
    coverage = df.n_targets.gt(0)
    kw = dict(zip(['mae','mae_lo','mae_hi','absolute_tail_mae','absolute_tail_lo','absolute_tail_hi',
                   'rmse','rmse_lo','rmse_hi','matched_empty_mae'],vals,strict=True))
    potential = df.unseen_count.sum()
    at = df.support_n_attempted.sum(); re = df.support_n_returned.sum()
    sa = df.sum_ae.sum(); ss = df.sum_se.sum(); nt = df.n_targets.sum()
    seed_mae = sb.groupby(['seed','family']).mae.mean().groupby('seed').mean()
    return dict(**kw,units='score_points_0_to_100', family_n=len(fm), tail_equivalent_families=len(fm)/4,
                tail_status='estimable' if len(fm)>=20 else 'descriptive_small_tail',
                seeds=df.seed.nunique(),scorable_rows=df.loc[coverage,'row'].nunique(),eligible_rows=df.row.nunique(),
                eligible_families=df.family.nunique(),scorable_row_events=int(coverage.sum()),eligible_row_events=len(df),
                scorable_row_fraction=coverage.mean(),target_cell_events=float(nt),
                per_seed_mae_min=seed_mae.min(),per_seed_mae_max=seed_mae.max(),
                target_observed_fraction=nt/potential if potential else np.nan,
                returned_mean=df.n_returned.mean(),no_return_rate=df.zero_query.mean(),
                unsupported_targets=int(df.unknown_target_count.sum()),
                mean_support_pairs_attempted=df.support_sum_attempted.sum()/at if at else np.nan,
                mean_support_pairs_returned=df.support_sum_returned.sum()/re if re else np.nan,
                case_weighted_mae=POINTS*sa/nt if nt else np.nan,
                case_weighted_rmse=POINTS*np.sqrt(ss/nt) if nt else np.nan)


def collapse_draws(d):
    d = d.assign(zero_query=d.n_returned.eq(0))
    idcols = KEY + CASE + ['fold','verified_siblings','siblings']
    return d.groupby(idcols,sort=False,dropna=False)[STATS+['zero_query']].mean().reset_index()


def case_lookup(d, protocol,regime,policy,k,decoder='cov'):
    d = d[(d.protocol==protocol)&(d.regime==regime)&(d.policy==policy)&(d.k==k)&(d.decoder==decoder)]
    assert not d.duplicated(CASE).any()
    if d.empty:
        return pd.DataFrame(columns=['mae','n_targets','n_returned','verified_siblings'],index=pd.MultiIndex.from_arrays([[]]*len(CASE),names=CASE))
    return normalize(d).set_index(CASE)


def together(cols):
    return pd.concat({k:v.mae for k,v in cols.items()},axis=1,join='inner')


def compare(k,ds, contrast, columns, lhs, rhs, subset='all', kind='difference', slice_name=None, which='mae', f3=None):
    # DataFrame columns are actual paired conditions, aligned by complete case identity before aggregation.
    d = columns.dropna().reset_index()
    if not len(d):
        return dict(dataset=ds,k=k,contrast=contrast,scope=subset,metric=which,estimate=np.nan,status='no_cases',family_n=0),[],[]
    names = list(columns.columns)
    g, gseed = by_family(d,names)
    idx = index_draws(len(g))
    x,y = g[lhs].to_numpy(),g[rhs].to_numpy()
    if which=='absolute_tail_mae':
        est = tail(x)-tail(y)
        dist = tail(x,idx)-tail(y,idx) # recompute each empirical upper quarter on each draw
    elif which=='rmse':
        est = np.sqrt(x.mean())-np.sqrt(y.mean())
        dist = np.sqrt(x[idx].mean(axis=1))-np.sqrt(y[idx].mean(axis=1))
    else:
        est = (x-y).mean()
        dist = (x-y)[idx].mean(axis=1)
    low,high = ci(dist)
    status = practical(low,high) if which!='absolute_tail_mae' or len(g)>=20 else 'descriptive_small_tail'
    seed_effect = []
    for seed, v in gseed.groupby('seed',sort=True):
        h = v.groupby('family').mean()
        value = (tail(h[lhs].to_numpy())-tail(h[rhs].to_numpy()) if which=='absolute_tail_mae'
                 else (np.sqrt(h[lhs].mean())-np.sqrt(h[rhs].mean()) if which=='rmse' else (h[lhs]-h[rhs]).mean()))
        seed_effect.append(dict(dataset=ds,k=k,contrast=contrast,scope=subset,metric=which,seed=seed,estimate=value,
                                family_n=len(h)))
    info = dict(dataset=ds,k=k,contrast=contrast,scope=subset,metric=which,estimate=est,lo=low,hi=high,status=status,
                units='score_points_0_to_100',interval='paired_family_percentile_conditional',
                family_n=len(g),tail_equivalent_families=len(g)/4,row_n=d.row.nunique(),row_events=len(d),
                seeds=d.seed.nunique(),paired_rotations=d.rotation.nunique(),
                seed_min=min(e['estimate'] for e in seed_effect),seed_max=max(e['estimate'] for e in seed_effect))
    # Fractional tail membership, recomputed in each bootstrap separately. Ties get deterministic order for reporting.
    def membership(s):
        ordered = s.sort_values(ascending=False,kind='stable')
        return pd.Series(np.clip(len(g)/4-np.arange(len(g)),0,1), index=ordered.index)
    tx,ty = membership(g[lhs]),membership(g[rhs])
    detail = [dict(dataset=ds,k=k,contrast=contrast,scope=subset,metric=which,family=f,
                   lhs_value=g.loc[f,lhs],rhs_value=g.loc[f,rhs],difference=g.loc[f,lhs]-g.loc[f,rhs],
                   lhs_tail_weight=tx[f] if which=='absolute_tail_mae' else np.nan,
                   rhs_tail_weight=ty[f] if which=='absolute_tail_mae' else np.nan,
                   measured_rows=d.loc[d.family==f,'row'].nunique()) for f in g.index]
    return info,detail,seed_effect


def contrasts(d, ds, out, fam, seeds, support):
    h = 2 if ds.startswith('oll') else 4
    get = lambda scheme,name,k=h,dec='cov':case_lookup(d,'common',scheme,name,k,dec)
    names = {f'{sc}_{p}':get(sc,p) for sc in ('row','blocked') for p in ('random','pooled')}
    for label,v in names.items():
        assert len(v),label
    frame = together(names)
    assert len(frame)==len(names['row_random'])
    shape_ref = names['row_random'].n_targets
    for tab in names.values():
        assert tab.n_targets.reindex(shape_ref.index).equals(shape_ref), (ds,'common-target denominator')
    sis = names['row_random'].verified_siblings
    for scope, data in [('all',frame),('row_fit_verified_sibling',frame.loc[sis.gt(0)])]:
        data = data.assign(row_advantage=data.row_random-data.row_pooled,blocked_advantage=data.blocked_random-data.blocked_pooled)
        for label,l,r in [('H1_row','row_random','row_pooled'),('H1_blocked','blocked_random','blocked_pooled'),
                          ('H1_interaction','row_advantage','blocked_advantage')]:
            a,b,c = compare(h,ds,label,data,l,r,subset=scope)
            out.append(a); fam.extend(b); seeds.extend(c)
        for sc in ('row','blocked'):
            ids = data.dropna().index
            for m in ('random','pooled'):
                tab = names[f'{sc}_{m}'].loc[ids]
                n = tab.n_targets.sum(); nt = tab.support_n_attempted.sum(); nr=tab.support_n_returned.sum()
                support.append(dict(dataset=ds,k=h,scope=scope,regime=sc,policy=m,families=ids.get_level_values('family').nunique(),
                    rows=ids.get_level_values('row').nunique(),row_events=len(ids),target_cell_events=n,
                    verified_sibling_row_event_fraction=tab.verified_siblings.gt(0).mean(),
                    group_sibling_row_event_fraction=tab.siblings.gt(0).mean(),
                    mean_verified_siblings=tab.verified_siblings.mean(),mean_group_siblings=tab.siblings.mean(),
                    available_probes=tab.n_returned.mean(),no_probe_fraction=tab.zero_query.mean(),
                    pair_support_attempted=tab.support_sum_attempted.sum()/nt if nt else np.nan,
                    pair_support_returned=tab.support_sum_returned.sum()/nr if nr else np.nan))
    comparisons = [
        ('H2_validation',('row_mean',h,'cov'),('family_mean',h,'cov')),
        ('H2_tail',('family_mean',h,'cov'),('family_tail',h,'cov')),
        ('P_empty_vs_tail',('mean',0,'cov'),('family_tail',h,'cov')),
        ('P_median_vs_tail',('median',0,'median'),('family_tail',h,'cov')),
        ('P_random_vs_tail',('random',h,'cov'),('family_tail',h,'cov')),
        ('P_pooled_vs_tail',('pooled',h,'cov'),('family_tail',h,'cov'))]
    for dec in ('rank1','factor','ridge'):
        comparisons += [(f'C_{p}_cov_vs_{dec}',(p,h,'cov'),(p,h,dec)) for p in ('pooled','family_tail')]
        comparisons += [(f'C_pooled_vs_tail_{dec}',('pooled',h,dec),('family_tail',h,dec))]
    for label,left,right in comparisons:
        aa,bb = get('blocked',*left), get('blocked',*right)
        if aa.empty or bb.empty:
            continue
        both = together(dict(reference=aa,proposal=bb))
        assert len(both)==len(aa)==len(bb)
        assert aa.n_targets.equals(bb.n_targets.reindex(aa.index))
        for which in ['mae','absolute_tail_mae','rmse']:
            if which=='rmse':
                both = pd.concat(dict(reference=aa.mse,proposal=bb.mse),axis=1,join='inner')
            a,b,c = compare(h,ds,label,both,'reference','proposal',which=which)
            out.append(a); fam.extend(b); seeds.extend(c)


def budget(d, ds, curves, coverage, bfam, thresh):
    sub = d[(d.protocol=='budget')&(d.regime=='blocked')&(d.policy=='family_tail')&(d.decoder=='cov')]
    if sub.empty:
        return
    score = normalize(sub)
    parts = []
    for k,v in score.groupby('k',sort=True):
        groups,_ = by_family(v,['mae','empty_mae','mse'])
        def matched(s):
            tmp = s.copy()
            tmp['paired_gain'] = tmp.empty_mae-tmp.mae
            ginc,_ = by_family(tmp,['paired_gain'])
            va = ginc.paired_gain.dropna().to_numpy()
            return (va.mean(),*ci(va[index_draws(len(va))].mean(axis=1))) if len(va) else (np.nan,)*3
        est,lo,hi=matched(v)
        parts.append(groups.mae.rename(k))
        xx = groups.reset_index()
        xx['k']=k; xx['dataset']=ds
        bfam.extend(xx.to_dict('records'))
        r = next(z for z in curves if z['dataset']==ds and z['protocol']=='budget' and z['regime']=='blocked'
                 and z['policy']=='family_tail' and z['decoder']=='cov' and z['k']==k)
        coverage.append(dict(**r,paired_empty_minus_panel=est,paired_empty_gain_lo=lo,paired_empty_gain_hi=hi))
    arr = pd.concat(parts,axis=1).to_numpy()
    if len(arr)<2:
        return
    point = avg(arr,axis=0)
    rs = avg(arr[index_draws(len(arr)),:],axis=1)
    estim = np.isfinite(point)&np.isfinite(rs).all(axis=0)
    offset = np.nan if not estim.any() else np.quantile(np.max(point[estim] - rs[:,estim], axis=1),.95)
    band = np.where(estim,point+max(offset,0) if np.isfinite(offset) else np.nan,np.nan)
    served = [r for r in coverage if r['dataset']==ds]
    for i,r in enumerate(served):
        assert r['k']==parts[i].name
        r['simultaneous_upper_95'] = band[i]
        r['band_status'] = 'estimable_conditional' if estim[i] else 'not_estimable'
        r['band_family_n'] = len(arr)
        r['min_scorable_row_fraction'] = .95
        r['coverage_status'] = 'passes_95pct_rows' if r['scorable_row_fraction']>=.95 else 'below_95pct_rows'
        r['budget_role'] = 'prespecified_MTEB' if ds=='mteb' else 'descriptive_OLL'
    for eps in (2,5):
        points = [r['k'] for r in served if np.isfinite(r['mae']) and r['mae']<=eps]
        enough = [r['k'] for r in served if np.isfinite(r['simultaneous_upper_95'])
                  and r['simultaneous_upper_95']<=eps and r['scorable_row_fraction']>=.95]
        label = ('not_reached_by_point_estimate' if not points else 'point_only_uncertain') if not enough else 'conditional_band_crossing'
        thresh.append(dict(dataset=ds,tolerance_points=eps,point_crossing=min(points,default=None),
                           qualifying_tested_k=min(enough,default=None),status=label,
                           largest_tested_k=max(r['k'] for r in served),
                           interpretation='observed_replay_conditional' if ds=='mteb' else 'descriptive_scope_check'))


def gains(ds, gain, out, gfam):
    keys = ['predicted_gain','realized_gain','alignment','update_cost','identity_error']
    for sc, dd in gain.groupby('regime'):
        fam, _ = by_family(dd,keys)
        fam *= POINTS**2
        fam['forecast_minus_realized'] = fam.predicted_gain-fam.realized_gain
        ix = index_draws(len(fam))
        for col in [*keys,'forecast_minus_realized']:
            z = fam[col].to_numpy()
            lo,hi=ci(z[ix].mean(axis=1))
            out.append(dict(dataset=ds,regime=sc,k=int(dd.k.iloc[0]),metric=col,estimate=z.mean(),lo=lo,hi=hi,
                            units='score_points_squared',family_n=len(fam),row_n=dd.row.nunique(),
                            row_events=len(dd),target_cell_events=dd.n_targets.sum(),
                            max_abs_identity_error=np.abs(dd.identity_error).max()*POINTS**2,
                            families_negative_realized=int(fam.realized_gain.lt(0).sum())))
        gfam.extend(fam.assign(dataset=ds,regime=sc,k=int(dd.k.iloc[0])).reset_index().to_dict('records'))


def composition(paths, tasks, out):
    # Every fit's test rows appear exactly once per split/seed. Score composition uses actual observed target cells.
    meta=[]
    tcomp=[]
    for fit_path, p in paths:
        fit = json.loads((fit_path/'fit.json').read_text())
        with np.load(fit_path/'predictions.npz',allow_pickle=False) as zz:
            truthmask = np.isfinite(zz['truth'])
        tab = p[(p.protocol=='budget')&(p.policy=='family_tail')&(p.decoder=='cov')]
        cnt = truthmask.sum(axis=0)
        for r in tab.itertuples(index=False):
            target = [int(z) for z in r.target.split(',') if z]
            panel = {int(z) for z in r.panel.split(',') if z}
            for j,name in enumerate(tasks.task):
                tcomp.append(dict(dataset=r.dataset,seed=r.seed,fold=r.fold,regime=r.regime,k=r.k,task=name,
                                  task_type=tasks.task_type.iloc[j],target_cell_events=cnt[j] if j in target else 0,
                                  roster_truth_events=cnt[j],panel_fits=int(j in panel),fit_n=1))
        meta.append(dict(dataset=fit['dataset'],seed=fit['seed'],fold=fit['fold'],regime=fit['regime'],
                         train_n=fit['training_n'],test_n=fit['test_n'],cpu_sec=fit['cpu_sec'],elapsed_sec=fit['elapsed_sec'],
                         max_rss_mb=fit['max_rss_mb'],panel_replays=len(p),total_distinct_mask_fits=p.distinct_returned_masks.sum(),
                         max_distinct_masks=p.distinct_returned_masks.max(),
                         **{f'plan_{k}':v for k,v in (fit['planning'] or {}).items()}))
    return meta,tcomp


def export(prepared, runs, output, datasets):
    curves, cons, cfamily, cseeds, supp, bresults, bfam, thresh, gg, gfam, acct, comp = ([] for _ in range(12))
    for ds in datasets:
        folders = sorted((runs/ds).glob('*/*/*/fit.json'))
        assert folders, ds
        sides = {(int(p.parent.parent.parent.name),p.parent.parent.name) for p in folders}
        assert set(SEEDS)=={s for s,_ in sides} and len(sides)==2*len(SEEDS),sides
        fits = [p.parent for p in folders]
        row_cases, gp, pa = [], [], []
        for f in fits:
            row_cases.append(collapse_draws(pd.read_parquet(f/'row_cases.parquet')))
            pa.append((f,pd.read_parquet(f/'panels.parquet')))
            if (f/'gain_cases.parquet').exists():
                gp.append(pd.read_parquet(f/'gain_cases.parquet'))
        d = pd.concat(row_cases,ignore_index=True)
        for key, z in d.groupby(KEY,sort=True):
            curves.append(dict(zip(KEY,key),**rows_summary(z)))
        contrasts(d,ds,cons,cfamily,cseeds,supp)
        budget(d,ds,curves,bresults,bfam,thresh)
        gains(ds,pd.concat(gp,ignore_index=True),gg,gfam)
        disk_name = 'mteb' if ds=='mteb_related_tasks' else ds
        a,c = composition(pa,pd.read_csv(prepared/f'{disk_name}_roster.csv'),output)
        acct.extend(a); comp.extend(c)
        print('Exported',ds,flush=True)
    for name,data in [('curves',curves),('contrasts',cons),('contrast_families',cfamily),('contrast_seeds',cseeds),
                      ('h1_support',supp),('budget',bresults),('budget_families',bfam),('budget_thresholds',thresh),
                      ('gain',gg),('gain_families',gfam),('fit_accounting',acct),('budget_task_composition_by_fit',comp)]:
        write(pd.DataFrame(data),output,name)
    cf = pd.DataFrame(comp)
    cf = cf.groupby(['dataset','regime','k','task','task_type'],as_index=False).sum(numeric_only=True).drop(columns=['seed','fold'])
    write(cf,output,'budget_task_composition')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--runs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--datasets',nargs='+',required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    export(a.prepared,a.runs,a.output,a.datasets)


if __name__=='__main__':
    main()
