"""Aggregate verified outer case arrays without treating cells or panels as replicates."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from threadpoolctl import threadpool_limits

from .data import Bank
from .run import outer_assignment, FOLDS
from .splits import rng_for

CURVE = ['protocol','stratum','k','selector','predictor']
PAIR = CURVE + ['reference','reference_predictor']
VIEW = ['protocol','stratum']
QUALIFY = ('pooled','max')
TRIO = ('pooled','mean','max')
BOOT = 1999
POINTWISE = 'descriptive_coarse_proxy_resampling_95'
NO_BAND = 'insufficient_support'


def fold_data(path, bank):
    p = pd.read_parquet(path/'panels.parquet')
    c = pd.read_parquet(path/'cases.parquet')
    t = pd.read_parquet(path/'returns.parquet')
    held = pd.read_parquet(path/'heldout.parquet')
    keys = ['panel_id','block','k','selector','draw']
    p['n_target_slots'] = p.targets.str.len()
    trial = t.merge(p[keys+['n_target_slots']],on='panel_id',validate='many_to_one')
    cell = c.merge(p[keys],on='panel_id',validate='many_to_one')
    if 'truth' not in cell:
        cell['truth'] = bank.scores[cell.row.to_numpy(),cell.task.to_numpy()]
    task_cols = bank.tasks[['lower','upper']].to_numpy()[cell.task]
    cell['absolute'] = np.abs(cell.truth-np.clip(cell.raw_prediction,task_cols[:,0],task_cols[:,1]))
    cell['squared'] = cell.absolute**2
    cell['raw_squared'] = (cell.truth-cell.raw_prediction)**2
    return p,cell,trial,held


def by_protocol(df):
    for name,d in df.groupby('block',sort=False):
        yield ('deployment' if name=='@complement' else f'block:{name}'),d
    yield 'fixed',df.loc[df.block!='@complement']


def row_means(df, columns):
    """Equal cells within row/draw, then equal scorable draws within model."""
    return df.groupby(['row','draw'],as_index=False,sort=False)[columns].mean().groupby('row')[columns].mean()


def curve_part(cell,trial):
    rr = row_means(cell,['absolute','squared'])
    distinct = cell.groupby(['row','task'],as_index=False,sort=False).absolute.mean()
    task = distinct.groupby('task').absolute.agg(['sum','count']).reset_index()
    counts = dict(n_panel_cells=len(cell),n_cells=len(distinct),
                  n_panel_target_slots=int(trial.n_target_slots.sum()),
                  n_panel_trials=len(trial),n_panel_scorable=int((trial.n_targets>0).sum()),
                  total_returns=int(trial.n_returns.sum()),
                  n_full_return_trials=int((trial.n_returns==trial.k).sum()),
                  n_zero_return_trials=int((trial.n_returns==0).sum()))
    return rr,task,counts


def novel_rows(bank):
    z = bank.rows
    counts = z.groupby('group').size()
    known = z.reported_link & (z.base_group.map(z.base_group.value_counts())>=2)
    return { 'complete_bank': set(np.flatnonzero(np.isfinite(bank.scores).all(axis=1))),
             'familiar_rows': set(np.flatnonzero(z.group.map(counts)>=2)),
             'reported_rows': set(np.flatnonzero(known)) }


def strata_curve(C,R,P,bank,split,stress):
    yield 'all',C,R
    if stress!='natural':
        return
    subsets = novel_rows(bank)
    for stratum, idx in subsets.items():
        relevant = ((stratum=='complete_bank' and bank.name=='mteb') or
                    (stratum=='familiar_rows' and split in {'group','familiar'}) or
                    (stratum=='reported_rows' and split=='group'))
        if relevant:
            yield stratum,C.loc[C.row.isin(idx)&(C.predictor=='affine')],R.loc[R.row.isin(idx)]
    if split=='group':
        p = P.loc[(P.block=='@complement') & P.selector.isin(QUALIFY)]
        mask = p.loc[p.k==p.groupby('selector').k.transform('max')].set_index('selector').targets.to_dict()
        ix = C.block.eq('@complement') & C.selector.isin(QUALIFY) & C.predictor.eq('affine')
        fixed = C.loc[ix]
        choose = np.zeros(len(fixed),dtype=bool)
        for s,S in mask.items():
            choose |= (fixed.selector.eq(s) & fixed.task.isin(S)).to_numpy()
        yield 'fixed_complement',fixed.loc[choose],R.loc[(R.block=='@complement')&R.selector.isin(QUALIFY)]


def curve_records(cell,trial,P,bank,split,stress):
    for stratum,C,R in strata_curve(cell,trial,P,bank,split,stress):
        trials = dict(by_protocol(R))
        for protocol,d in by_protocol(C):
            if stratum!='all' and protocol not in {'fixed','deployment'}:
                continue
            rt = trials[protocol].groupby(['k','selector'],sort=False)
            for (k,s,a),tmp in d.groupby(['k','selector','predictor'],sort=False):
                t = rt.get_group((k,s))
                if stratum=='fixed_complement':
                    # Nested policies: only the largest-budget's target slots and recorded labels.
                    largest = R.loc[R.selector.eq(s)&R.k.eq(R.loc[R.selector.eq(s),'k'].max()),
                                    ['row','n_targets','n_target_slots']]
                    t=t.drop(columns=['n_targets','n_target_slots']).merge(largest,on='row',validate='one_to_one')
                yield (protocol,stratum,int(k),s,a),curve_part(tmp,t)


def pair_tables(P,C,R,path):
    perfit = pd.read_parquet(path/'fits.parquet').set_index('block')
    arm = {(s,a):d for (s,a),d in C.groupby(['selector','predictor'],sort=False)}
    key = ['block','k','row','task']
    cols = ['draw','panel_id','absolute','squared','raw_squared']
    tr = R.set_index(['panel_id','row'])[['returned_mask','n_returns']]
    order = [('max','mean'),('mean','pooled'),('max','pooled'),('pooled','random'),
             ('pooled','diverse'),('pooled','popular'),('max','random')]
    tasks = pd.read_parquet(path/'centers.parquet').set_index('task')
    for a,b in order:
        x = arm[a,'affine'][key+cols]
        y = arm[b,'affine'][key+cols]
        # Deterministic first arm, random second arm may contribute many shared cells.
        joined = x.merge(y,on=key,suffixes=('_a','_b'),validate='one_to_many')
        joined['draw'] = joined.draw_b
        joined = joined.join(tr,on=['panel_id_a','row']).rename(columns={'returned_mask':'returned_a','n_returns':'n_a'})
        joined = joined.join(tr,on=['panel_id_b','row']).rename(columns={'returned_mask':'returned_b','n_returns':'n_b'})
        joined['support'] = ~joined.block.map(perfit.fallback)
        yield (a,'affine',b,'affine'),joined
    # Zero-probe comparators computed on exactly the evaluated tasks, also deployment complements.
    for a in ('pooled','max','random'):
        x = arm[a,'affine']
        for b,c in [('centre_mean','mu'),('centre_median','median')]:
            joined = x[key+['draw','panel_id','absolute','squared','raw_squared']].rename(columns={p:p+'_a' for p in cols[1:]})
            base = np.abs(x.truth-x.task.map(tasks[c]))
            joined['absolute_b'] = base
            joined['squared_b'] = base**2
            joined['raw_squared_b'] = base**2
            yield (a,'affine',b,b),joined
    for (s,a),x in arm.items():
        if a not in {'rank1','factor','trees'}:
            continue
        y = arm[s,'affine']
        joined = x[key+cols].merge(y[['panel_id','row','task','absolute','squared','raw_squared']],
                                  on=['panel_id','row','task'],suffixes=('_a','_b'),validate='one_to_one')
        yield (s,a,s,'affine'),joined


def pair_records(P,C,R,path,rank_output,held):
    for (a,pa,b,pb),d in pair_tables(P,C,R,path):
        shared = a in TRIO and b in TRIO and pa==pb=='affine'
        if shared:
            rank_output.append(matched_risk_rows(P,d,held,a,b))
        for protocol,df in by_protocol(d):
            if protocol.startswith('block:') and not shared:
                continue
            K = sorted(P.loc[P.block.eq('@complement') if protocol=='deployment' else P.block.ne('@complement'),'k'].unique())
            if protocol.startswith('block:'):
                K = sorted(P.loc[P.block.eq(protocol[6:]),'k'].unique())
            views = {'all':df}
            if shared:
                views.update(paired_full_returns=df.loc[df.n_a.eq(df.k)&df.n_b.eq(df.k)],
                             train_supported=df.loc[df.support],
                             different_returns=df.loc[df.returned_a.ne(df.returned_b)])
            for stratum,values in views.items():
                by_k = dict(tuple(values.groupby('k',sort=False)))
                for k in K:
                    v = by_k.get(k,values.iloc[:0])
                    rr = row_means(v,['absolute_a','absolute_b','raw_squared_a','raw_squared_b'])
                    yield (protocol,stratum,int(k),a,pa,b,pb),(rr,len(v[['row','task']].drop_duplicates()),len(v))


def random_panel_spread(C,H):
    """Within held-out fold and target block only; variation across panels, not sampling error."""
    u=C.loc[C.selector.eq('random')&C.predictor.eq('affine'),['block','k','draw','row','absolute']]
    u=u.groupby(['block','k','draw','row'],as_index=False).absolute.mean()
    u=u.merge(H[['row','unit']],on='row',validate='many_to_one')
    r=u.groupby(['block','k','draw','unit'],as_index=False).absolute.mean()
    r=r.groupby(['block','k','draw'],as_index=False).absolute.mean()
    out=[]
    for (block,k),z in r.groupby(['block','k'],sort=False):
        lo,hi=np.quantile(z.absolute,[.1,.9])
        out.append(dict(block=block,k=k,n_scorable_draws=len(z),draw_mean_mae=z.absolute.mean(),
                        draw_sd_mae=float(z.absolute.std(ddof=0)),draw_q10_mae=lo,draw_q90_mae=hi))
    return pd.DataFrame(out)


def overlap_support(masks,S,T,scenario):
    n = masks['group_counts'][scenario]
    idx = {int(i):j for j,i in enumerate(masks['eligible'])}
    s,t = [idx[i] for i in S],[idx[i] for i in T]
    pt = n[np.ix_(s,t)].ravel()
    ss = n[np.ix_(s,s)][np.triu_indices(len(s),k=1)]
    return dict(argmax_probe_target_median=float(np.median(pt)) if len(pt) else np.nan,
                argmax_probe_probe_median=float(np.median(ss)) if len(ss) else np.nan,
                argmax_probe_target_weight=float(np.mean(pt/(pt+20))) if len(pt) else np.nan,
                argmax_probe_probe_weight=float(np.mean(ss/(ss+20))) if len(ss) else np.nan)


def audit_pairs(P,R,F,masks):
    """Do not conflate planned sets with the partitions of returned scores."""
    out = []
    by = R.loc[(R.selector.isin(TRIO))].set_index('panel_id')
    idx_sc = list(masks['moments_group_names'])
    for (block,k),panels in P.loc[P.selector.isin(TRIO)].groupby(['block','k'],sort=False):
        s = panels.set_index('selector')
        maxrow = s.loc['max']
        args = F.loc[block,'supported_scenarios']
        active = args[int(np.argmax(maxrow.scenario_risks))] if len(args)>=3 else ''
        audit = overlap_support(masks,maxrow.panel,maxrow.targets,idx_sc.index(active)) if active else {}
        for a,b in [('max','mean'),('mean','pooled'),('max','pooled')]:
            A,B = s.loc[a],s.loc[b]
            ar,br = (by.loc[j].reset_index(drop=True) for j in [A.panel_id,B.panel_id])
            assert ar.row.tolist()==br.row.tolist()
            sa,sb = set(A.panel),set(B.panel)
            both = ar.n_targets.gt(0) & br.n_targets.gt(0)
            diff = ar.returned_mask.ne(br.returned_mask)
            out.append(dict(block=block,k=k,selector=a,reference=b,plan_diff=sa!=sb,
                            n_probes_replaced=len(sa-sb),n_models=len(ar),n_diff_returns=int(diff.sum()),
                            n_models_each_has_targets=int(both.sum()),n_diff_each_has_targets=int((diff&both).sum()),
                            n_both_full_returns=int((ar.n_returns.eq(k)&br.n_returns.eq(k)).sum()),
                            fallback=bool(F.loc[block,'fallback']),argmax_group_active=active if a=='max' else '',
                            **(audit if a=='max' else {})))
    return pd.DataFrame(out)


def risk_calibration(P,C,R,H):
    p = P.loc[P.selector.isin(TRIO),['panel_id','block','k','selector','risk_pool','risk_mean_scenario','risk_max_scenario']]
    c = C.loc[C.predictor.eq('affine'),['panel_id','row','task','raw_squared']]
    c = c.loc[c.panel_id.isin(p.panel_id)]
    z = c.merge(R[['panel_id','row','k','n_returns']],on=['panel_id','row'],validate='many_to_one')
    z['full'] = z.n_returns.eq(z.k)
    z = z.merge(H[['row','unit']],on='row',validate='many_to_one')
    # Within panel and subgroup, weight models equally (then cells equally within model).
    x = z.groupby(['panel_id','unit','full','row'],as_index=False).raw_squared.agg(mse='mean',n_targets='size')
    x['target_loss'] = x.mse*x.n_targets
    g = x.groupby(['panel_id','unit','full'],as_index=False).agg(realized_mse=('mse','mean'),
                       n_models=('row','size'),n_cells=('n_targets','sum'))
    return g.merge(p,on='panel_id',validate='many_to_one')


def bootstrap_weights(labels):
    rng = rng_for('descriptive-coarse-resampling',*labels)
    g = len(labels)
    return rng.multinomial(g,np.full(g,1/g),size=BOOT)


def summarize_groups(rr,bank,groups,current,paired=False):
    # Each row appears once per curve or effect after within-row draw averaging.
    if not len(rr):
        return {},None
    if not rr.index.is_unique:
        raise ValueError('Outer model row repeated across folds')
    idx = rr.index.to_numpy()
    rr = rr.assign(unit=groups[idx],coarse=current[idx])
    a,b = ('absolute_a','absolute_b') if paired else ('absolute','squared')
    grp = rr.groupby(['unit','coarse'],as_index=False).agg(
        mae=(a,'mean'),reference=(b,'mean'),n_models=(a,'size'))
    assert not grp.unit.duplicated().any()
    agg = dict(mae=grp.mae.mean(),n_models=len(rr),n_groups=len(grp),
               row_macro_mae=rr[a].mean(),q90=float(np.quantile(grp.mae,.9,method='linear')),
               fraction_groups_le2=grp.mae.le(2).mean(),fraction_groups_le5=grp.mae.le(5).mean(),
               fraction_models_le2=rr[a].le(2).mean(),fraction_models_le5=rr[a].le(5).mean(),
               group_row_neff=float(len(rr)**2/np.square(grp.n_models).sum()))
    if paired:
        grp['delta'] = grp.mae-grp.reference
        agg.update(mae_ref=grp.reference.mean(),delta_mae=grp.delta.mean(),
                   q90_ref=float(np.quantile(grp.reference,.9,method='linear')),
                   delta_q90=float(np.quantile(grp.mae,.9)-np.quantile(grp.reference,.9)))
    else:
        agg.update(rmse=float(np.sqrt(grp.reference.mean())))
        grp=grp.rename(columns={'reference':'mse'})
    co = grp.groupby('coarse').agg(total=('delta' if paired else 'mae','sum'),number=('mae','size')).sort_index()
    # This resamples coarser proxies (which may be dependent too), holds all trained folds fixed,
    # and preserves the original weighting of proxy-group summaries within sampled coarse clusters.
    agg.update(interval_type='unsupported',lo=np.nan,hi=np.nan,n_coarse_clusters=len(co))
    if len(co)>=8:
        W = bootstrap_weights(tuple(co.index))
        values = (W@co.total.to_numpy())/(W@co.number.to_numpy())
        lo,hi=np.quantile(values,[.025,.975])
        agg.update(interval_type=POINTWISE,lo=lo,hi=hi)
    return agg,grp


def info_counts(H, bank, split, stratum):
    idx = novel_rows(bank).get(stratum)
    U = H if idx is None else H.loc[H.row.isin(idx)]
    return dict(n_rows_heldout=len(U),n_groups_heldout=U.unit.nunique())


def summarize_regime(prepared, raw, out, bank_name, split, stress):
    bank = Bank.load(prepared,bank_name)
    paths = [raw/bank_name/split/stress/f'fold{f}' for f in range(FOLDS)]
    cs,ps = {},{}
    held, audits, risk, ranking, supports, exact, timing, random_spread = [],[],[],[],[],[],[],[]
    tags = dict(bank=bank_name,split=split,stress=stress)
    for fold,path in enumerate(paths):
        meta = json.loads((path/'DONE.json').read_text())
        P,C,R,H = fold_data(path,bank)
        held.append(H.assign(fold=fold))
        random_spread.append(random_panel_spread(C,H).assign(fold=fold,**tags))
        F = pd.read_parquet(path/'fits.parquet')
        support = F.drop(columns=['eligible_probes','fixed_targets','supported_scenarios','budgets']).assign(
            supported_scenarios=F.supported_scenarios.str.len(),budgets=F.budgets.map(lambda x:' '.join(map(str,x))),
            fold=fold,**tags,n_train=meta['n_train'],n_test=meta['n_test'],n_tasks=meta['n_tasks'],
            pooled_floor_count=meta['pool_eigenvalues_floored'],training_density=meta['train_labels_used']/(meta['n_train']*meta['n_tasks']),
            train_labels_used=meta['train_labels_used'],train_labels_original=meta['train_labels_original'],
            repaired_columns=meta['repaired_columns'])
        supports.append(support)
        with np.load(path/'train_masks.npz') as masks:
            audits.append(audit_pairs(P,R,F.set_index('block'),masks).assign(fold=fold,**tags))
        times = dict(meta['timings'])
        timing.append(dict(fold=fold,**tags,**times,**meta['tuned'],cpu_seconds=meta['cpu_seconds'],
                           wall_seconds=meta['wall_seconds'],n_panels=meta['n_panels'],n_predictions=meta['n_predictions']))
        if (path/'exact_train.parquet').exists():
            exact.append(pd.read_parquet(path/'exact_train.parquet').assign(fold=fold,**tags))
        if split=='group':
            risk.append(risk_calibration(P,C,R,H).assign(fold=fold,**tags))
        for key,stats in curve_records(C,R,P,bank,split,stress):
            cs.setdefault(key,[]).append(stats)
        ranks = []
        for key,stats in pair_records(P,C,R,path,ranks,H):
            ps.setdefault(key,[]).append(stats)
        ranking += [d.assign(fold=fold,**tags) for d in ranks]
        print('summarized fold',fold,tags,flush=True)
    _,groups=outer_assignment(bank,split)
    coarse=bank.rows.coarse_group.to_numpy(dtype=str)
    H=pd.concat(held,ignore_index=True)
    curves,pairs,curve_group,pair_group=[],[],[],[]
    curve_strata = {s:info_counts(H,bank,split,s) for s in set(key[1] for key in cs)}
    for key,v in sorted(cs.items()):
        protocol,stratum,k,s,p=key
        rr=pd.concat([x[0] for x in v])
        res,g=summarize_groups(rr,bank,groups,coarse)
        tk=pd.concat([x[1] for x in v]).groupby('task')[['sum','count']].sum()
        metrics={f:sum(x[2][f] for x in v) for f in v[0][2]}
        h=curve_strata[stratum]
        rec=dict(zip(CURVE,key),**tags,**metrics,**res,**h,n_tasks=len(tk),n_folds=len(v),
                 task_macro_mae=(tk['sum']/tk['count']).mean(),
                 mean_returns=metrics['total_returns']/metrics['n_panel_trials'],
                 fraction_full_returns=metrics['n_full_return_trials']/metrics['n_panel_trials'],
                 fraction_zero_returns=metrics['n_zero_return_trials']/metrics['n_panel_trials'],
                 fraction_rows_with_labels=len(rr)/h['n_rows_heldout'])
        curves.append(rec)
        if g is not None and protocol in {'fixed','deployment'} and s in (*TRIO,'random') and p=='affine' and stress=='natural':
            curve_group.append(g.assign(**dict(zip(CURVE,key)),**tags))
    for key,v in sorted(ps.items()):
        protocol,stratum,k,a,p,b,q=key
        rr=pd.concat([x[0] for x in v])
        res,g=summarize_groups(rr,bank,groups,coarse,paired=True)
        if not len(rr):
            res.update(n_models=0,n_groups=0,interval_type='unsupported')
        pairs.append(dict(zip(PAIR,key),**tags,**res,n_cells=sum(x[1] for x in v),
                          n_panel_cells=sum(x[2] for x in v),n_folds=len(v)))
        if g is not None and protocol in {'fixed','deployment'} and a in TRIO and b in TRIO and p==q=='affine' and stress=='natural':
            pair_group.append(g.assign(**dict(zip(PAIR,key)),**tags))
    final = out/bank_name/split/stress
    final.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(curves).to_csv(final/'curves.csv',index=False)
    pd.DataFrame(pairs).to_csv(final/'effects.csv',index=False)
    for data,name in [(curve_group,'group_errors'),(pair_group,'paired_group_errors'),(risk,'risk_panel_group'),(ranking,'risk_rank_pairs')]:
        if data:
            pd.concat(data,ignore_index=True).to_parquet(final/f'{name}.parquet',compression='zstd',index=False)
    for data,name in [(supports,'support'),(audits,'disagreement'),(exact,'exact_train'),(random_spread,'random_spread')]:
        if data:
            pd.concat(data,ignore_index=True).to_csv(final/f'{name}.csv',index=False)
    pd.DataFrame(timing).to_csv(final/'timing.csv',index=False)


def check_risks(risk):
    out = []
    for keys,d in risk.groupby(['bank','split','stress','full','selector'],sort=False):
        for pred in ('risk_pool','risk_mean_scenario','risk_max_scenario'):
            sub = d.dropna(subset=[pred])
            if not len(sub):
                continue
            r = spearmanr(sub[pred],sub.realized_mse).statistic if len(sub)>1 else np.nan
            out.append(dict(zip(['bank','split','stress','full','selector'],keys),predicted_risk=pred,
                            n_group_panel_records=len(sub),n_cells=sub.n_cells.sum(),rank_correlation=r,
                            mean_predicted_mse=sub[pred].mean(),mean_realized_mse=sub.realized_mse.mean(),
                            n_test_groups=sub.unit.nunique()))
    return pd.DataFrame(out)


def matched_risk_rows(P,d,H,a,b):
    """Fixed target blocks; compare trained orderings to identical actual labels.

    Predicted risks use all targets of the block, which may be selectively recorded.
    Realized MSE averages observed targets per model and then models in the held group.
    """
    d=d.loc[(d['block']!='@complement')&(d.n_a==d.k)&(d.n_b==d.k)&d.support &
            (d.returned_a!=d.returned_b)].copy()
    d['raw_gap']=d.raw_squared_a-d.raw_squared_b
    index=['block','k','panel_id_a','panel_id_b']
    per_row=d.groupby(index+['row'],as_index=False).raw_gap.agg(realized_mse_gap='mean',n_cells='size')
    per_row=per_row.merge(H[['row','unit']],on='row',validate='many_to_one')
    per_group=per_row.groupby(index+['unit'],as_index=False).agg(realized_mse_gap=('realized_mse_gap','mean'),
                            n_models=('row','size'),n_cells=('n_cells','sum'))
    p=P.set_index('panel_id')
    for kind in ('risk_pool','risk_mean_scenario','risk_max_scenario'):
        per_group[kind+'_gap']=per_group.panel_id_a.map(p[kind])-per_group.panel_id_b.map(p[kind])
    return per_group.assign(selector=a,reference=b)


def summarize_rank(ranks):
    out=[]
    keys=['bank','split','stress','selector','reference']
    for key,d in ranks.groupby(keys,sort=False):
        for pred in ('risk_pool_gap','risk_mean_scenario_gap','risk_max_scenario_gap'):
            x,y=d[pred],d.realized_mse_gap
            keep=~np.isclose(x,0,atol=1e-10)&~np.isclose(y,0,atol=1e-10)
            xx,yy=x[keep],y[keep]
            out.append(dict(zip(keys,key),predicted_gap=pred,n_group_panel_pairs=len(d),n_tie_excluded=int((~keep).sum()),
                            n_models_exposures=int(d.n_models.sum()),n_case_exposures=int(d.n_cells.sum()),
                            direction_agreement=float((np.sign(xx)==np.sign(yy)).mean()),
                            rank_correlation=float(spearmanr(xx,yy).statistic) if len(xx)>1 else np.nan))
    return pd.DataFrame(out)


def decisions(curves):
    d=curves.loc[curves.split.eq('group')&curves.stress.eq('natural')&curves.protocol.eq('deployment') &
                 curves.selector.isin(QUALIFY)&curves.predictor.eq('affine')]
    points=d.loc[d.stratum.eq('all')].merge(d.loc[d.stratum.eq('fixed_complement'),['bank','selector','k','mae','n_models','n_groups','n_cells']],
        on=['bank','selector','k'],suffixes=('','_fixed_complement'),validate='one_to_one')
    points['upper95']=np.nan
    points['band_scope']='joint_across_pooled_and_max_and_supported_budgets_by_bank'
    points['status']=NO_BAND
    points['reason']=points.bank.map({'mteb':'Fewer than 20 replicated scorable groups with documented links; neither name-series proxies nor coarser publisher links verify independent ancestry.',
        'open':'Mostly unresolved base-link ancestry; architecture-plus-lineage grouped as few effective large clusters; component bootstrap not a family-population bound.'})
    drows=[]
    for (bank,sel),z in points.groupby(['bank','selector'],sort=True):
        for tol in (2,5):
            drows.append(dict(bank=bank,selector=sel,tolerance=tol,tested_k=' '.join(map(str,sorted(z.k))),
                              status=NO_BAND,selected_k=np.nan,descriptive_first_k=z.loc[z.mae.le(tol),'k'].min(),
                              fixed_complement_first_k=z.loc[z.mae_fixed_complement.le(tol),'k'].min(),
                              band_scope=z.band_scope.iloc[0],reason=z.reason.iloc[0]))
    return points,pd.DataFrame(drows)


def source_summary(prepared):
    rec=[]
    for name in ['mteb','open']:
        b=Bank.load(prepared,name)
        f=json.loads((prepared/name/'flow.json').read_text())
        f.update(fully_observed_rows=int(np.isfinite(b.scores).all(axis=1).sum()),
                 duplicate_score_vectors_extra_rows=int(pd.DataFrame(b.scores).duplicated().sum()),
                 recorded_fraction=float(np.isfinite(b.scores).mean()),
                 n_rows_reported_link=int(b.rows.reported_link.sum()))
        for group in ['base_group','group','coarse_group']:
            s=b.rows[group].value_counts()
            f.update({f'{group}_count':len(s),f'{group}_size_neff':len(b.rows)**2/(s**2).sum(),
                      f'{group}_largest':int(s.max()),f'{group}_size_ge10':int(s.ge(10).sum()),
                      f'{group}_singletons':int(s.eq(1).sum())})
        f['known_replicated_groups']=b.rows.loc[b.rows.reported_link].groupby('base_group').size().ge(5).sum()
        rec.extend(dict(bank=name,measure=k,value=v) for k,v in f.items())
    return pd.DataFrame(rec)


def score_blind_split_audit(prepared):
    """Assignments are metadata-only. Equality of score vectors is audited after split."""
    results=[]
    for name in ['mteb','open']:
        b=Bank.load(prepared,name)
        vectors=pd.util.hash_pandas_object(pd.DataFrame(b.scores),index=False).to_numpy()
        for split in ['group','familiar','coarse']:
            f,unit=outer_assignment(b,split)
            for fold in range(FOLDS):
                hold=f==fold; train=~hold
                z=b.rows.loc[hold]
                g=pd.Series(unit[hold]).value_counts()
                results.append(dict(bank=name,split=split,fold=fold,n_train=int(train.sum()),n_test=int(hold.sum()),
                    n_test_groups=len(g),n_effective_by_group_size=float(hold.sum()**2/(g**2).sum()),
                    n_rows_with_familiar_group=int(z.group.isin(b.rows.loc[train,'group']).sum()),
                    n_rows_with_reported_link=int(z.reported_link.sum()),
                    n_test_rows_with_exact_score_vector_also_in_training=int(np.isin(vectors[hold],vectors[train]).sum()),
                    n_known_replicated_scored_groups=int(z.loc[z.reported_link].groupby('base_group').size().ge(5).sum())))
    return pd.DataFrame(results)


def collect(prepared, partial, output):
    output.mkdir(parents=True,exist_ok=True)
    for name in ['curves','effects','support','disagreement','exact_train','timing','random_spread']:
        parts=sorted(partial.glob(f'*/*/*/{name}.csv'))
        merged=pd.concat([pd.read_csv(c) for c in parts],ignore_index=True)
        merged.to_csv(output/f'{name}.csv',index=False)
        if name=='curves':
            p,d=decisions(merged)
            p.to_csv(output/'decision_points.csv',index=False)
            d.to_csv(output/'decisions.csv',index=False)
        if name=='effects':
            z=merged.query('bank=="mteb" and split=="group" and stress=="natural" and protocol=="fixed" and stratum=="all" and k==2 and selector=="max" and reference=="mean" and predictor=="affine"').copy()
            z['upper95_macro']=np.nan
            z['upper95_tail']=np.nan
            z['macro_margin']=.5
            z['tail_margin']=0.
            z['status']='insufficient_support_for_joint_claim'
            z['reason']='Proxy labels, unresolved lineage, and fewer than 40 defensibly distinct scorable groups.'
            z.to_csv(output/'tail_gate.csv',index=False)
    for name in ['group_errors','paired_group_errors','risk_panel_group','risk_rank_pairs']:
        parts=sorted(partial.glob(f'*/*/*/{name}.parquet'))
        merged=pd.concat([pd.read_parquet(c) for c in parts],ignore_index=True)
        merged.to_parquet(output/f'{name}.parquet',index=False,compression='zstd')
        if name=='risk_panel_group':
            check_risks(merged).to_csv(output/'risk_checks.csv',index=False)
        elif name=='risk_rank_pairs':
            summarize_rank(merged).to_csv(output/'risk_rank_checks.csv',index=False)
        elif name=='group_errors':
            hot=merged.loc[merged.split.eq('group')&merged.stress.eq('natural')&merged.stratum.eq('all')]
            hot.to_csv(output/f'{name}.csv',index=False)
        elif name=='paired_group_errors':
            hot=merged.loc[merged.split.eq('group')&merged.stress.eq('natural')&merged.k.eq(2)&merged.protocol.eq('fixed')]
            hot.to_csv(output/f'{name}.csv',index=False)
    source_summary(prepared).to_csv(output/'source_summary.csv',index=False)
    score_blind_split_audit(prepared).to_csv(output/'split_audit.csv',index=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prepared',type=Path)
    p.add_argument('raw',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('--bank',choices=['open','mteb'])
    p.add_argument('--split',default='group')
    p.add_argument('--stress',default='natural')
    p.add_argument('--collect',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.collect:
            collect(a.prepared,a.work,a.collect)
        else:
            summarize_regime(a.prepared,a.raw,a.work,a.bank,a.split,a.stress)


if __name__=='__main__':
    main()
