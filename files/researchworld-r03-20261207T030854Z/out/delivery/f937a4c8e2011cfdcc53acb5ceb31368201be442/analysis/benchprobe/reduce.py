"""Reduce validated shards to paired, family-macro curves, contrasts, and coverage."""
from collections import Counter, defaultdict
from functools import lru_cache
import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .extract import dump, read
from .fetch import sha256
from .replay import read_gzip
from .splits import token

NBOOT = 10_000
COLUMNS = ['suite','fold','regime','method','actual_method','k','draw','row','status','probes','targets',
           'se','ae','raw_se','nominal','mean_se','mean_se_B','mse_lower','mse_upper']
PP = 100.
PP2 = PP*PP
IDX = ['suite','regime','method','k','fold','row']


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k,v in o.items()}
    if isinstance(o, (tuple,list)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.int64,np.int32,np.int8)):
        return int(o)
    if isinstance(o, (float, np.floating, np.float64)):
        return float(o) if math.isfinite(o) else None
    return o


def stat_batch(batch):
    col = {name: batch.column(name) for name in batch.schema.names}
    n = batch.num_rows
    r = pc.list_parent_indices(col['targets']).to_numpy(zero_copy_only=False)
    tar = pc.list_flatten(col['targets']).to_numpy(zero_copy_only=False)
    s = {k: pc.list_flatten(col[k]).to_numpy(zero_copy_only=False) for k in ['se','ae','raw_se','nominal','mean_se']}
    vals = {k: col[k].to_numpy(zero_copy_only=False) for k in IDX+['actual_method','status','draw','mean_se_B','mse_lower','mse_upper']}
    fc = np.isfinite(s['se'])
    nsc = np.bincount(r[fc], minlength=n)
    val = vals['status']
    avail = (val=='ok') | (val=='no_observed_target')
    vals['probe_ok'] = avail.astype(np.int32)
    vals['has_score'] = (val=='ok').astype(np.int32)
    vals['n_scored'] = nsc
    vals['n_recorded'] = np.bincount(r[np.isfinite(s['mean_se'])], minlength=n)
    vals['n_target'] = pc.list_value_length(col['targets']).to_numpy(zero_copy_only=False)
    for k in s:
        jj = fc if k != 'nominal' else (fc & np.isfinite(s[k]))
        count = np.bincount(r[jj], minlength=n)
        num = np.bincount(r[jj], weights=s[k][jj], minlength=n)
        vals[k] = np.divide(num, count, out=np.full(n,np.nan), where=count > 0)
    vals['composition'] = vals['mean_se_B']-vals['mean_se']
    vals['prediction_gain'] = vals['mean_se']-vals['se']
    vals['total_gain'] = vals['mean_se_B']-vals['se']
    if not np.allclose(vals['total_gain'], vals['composition']+vals['prediction_gain'], equal_nan=True, atol=1e-15):
        raise ValueError('mean-anchor identity violated')
    # Task-wise observed support. Unqueried case targets contribute attempts but
    # unobserved or unreplayed cases never contribute a numeric loss.
    tasks = pd.DataFrame({k: vals[k][r] for k in IDX})
    tasks['target'] = tar
    tasks['squared_error'] = np.where(fc,s['se'],0.)
    tasks['abs_error'] = np.where(fc,s['ae'],0.)
    tasks['probe_ok'] = avail[r]
    tasks['recorded'] = np.isfinite(s['mean_se'])
    tasks['n_score'] = fc
    tasks['n_attempt'] = 1
    vals['n_attempt'] = 1
    compact_tasks = tasks.groupby(IDX+['target'],sort=False,observed=True).sum().reset_index()
    return pd.DataFrame(vals), compact_tasks


def collapse_cases(cases, d):
    # Raw audit targets are combined with target-count weighting. Every audit
    # rotation has the same number of random draws at a given k in these suites.
    scores = ['se','ae','raw_se','nominal','mean_se','mean_se_B','composition','prediction_gain','total_gain','mse_lower','mse_upper']
    counts = ['n_scored','n_recorded','n_target','probe_ok','has_score','n_attempt']
    by = cases.groupby(IDX, sort=False, observed=True)
    z = by.agg({**{k:'mean' for k in scores}, **{k:'sum' for k in counts}, 'actual_method':'first'}).reset_index()
    aud = cases[cases['regime'].str.startswith('audit-')].copy()
    aud['regime'] = 'audit'
    # Denominators for audit are fixed by design, but observed weight computation
    # remains explicit. All audit fits score complete rows on every rotation.
    if not (aud.n_scored == aud.n_target).all():
        raise ValueError('rotated audit unexpectedly lost target observations')
    a = aud.groupby(IDX, sort=False, observed=True)
    az = a.agg({**{k:'sum' for k in counts}, 'actual_method':'first'})
    for k in scores:
        score_weights = np.where(aud[k].notna(), aud['n_target'], 0.)
        aw = aud[IDX].copy()
        aw['wb'] = np.nan_to_num(aud[k].to_numpy()) * score_weights
        aw['w'] = score_weights
        ass = aw.groupby(IDX,sort=False,observed=True)[['wb','w']].sum()
        az[k] = ass['wb']/ass['w'].replace(0.,np.nan)
    z = pd.concat([z,az.reset_index()],ignore_index=True)
    i = z['row'].to_numpy(dtype=int)
    z['family'] = np.where(z['regime']=='coarse', np.asarray(d['coarse_lineage'])[i], np.asarray(d['lineage'])[i])
    z['row_id'] = np.asarray(d['row_ids'])[i]
    return z


def task_rows(task, d):
    ix = IDX+['target']
    f = task.groupby(ix,sort=False,observed=True).sum().reset_index()
    f['squared_error'] = f['squared_error']/f['n_score'].replace(0,np.nan)
    f['abs_error'] = f['abs_error']/f['n_score'].replace(0,np.nan)
    # Task audit rotation is uniquely determined by target ID.
    r = f[f['regime'].str.startswith('audit-')].copy()
    r['regime'] = 'audit'
    f = pd.concat([f,r],ignore_index=True)
    i = f['row'].to_numpy(dtype=int)
    f['family'] = np.where(f.regime=='coarse', np.asarray(d['coarse_lineage'])[i], np.asarray(d['lineage'])[i])
    ft = f.groupby(['suite','regime','method','k','target','family'], sort=False, observed=True).agg(
        se=('squared_error','mean'), ae=('abs_error','mean'), scored_rows=('squared_error','count'),
        expected_rows=('n_attempt','size'), target_attempt=('n_attempt','sum'),
        target_probe_ok=('probe_ok','sum'), target_recorded=('recorded','sum'), target_scored=('n_score','sum')).reset_index()
    return ft


def load(run, design):
    meta = read(run/'producer.json')
    if meta['phase'] != 'production':
        raise ValueError('a constructed smoke cannot be reduced into real results')
    parts, task_parts, cost, panels = [], [], [], []
    designs = {}
    for s in ('mteb','oll'):
        d = read(design/f'{s}_splits.json')
        designs[s] = d
        if sha256(design/f'{s}_splits.json') != meta['splits'][s]:
            raise ValueError('split digest changed')
        for f in d['folds']:
            fol = int(f['fold'])
            base = run/f'{s}-{fol}'
            c = read(base/'done.json')
            if c['fingerprint'] != meta['fingerprint']:
                raise ValueError('shard fingerprint mismatch')
            if any(sha256(base/name) != sh for name,sh in c['files'].items()):
                raise ValueError(f'invalid shard digest: {base}')
            loss, task = [], []
            for chunk in pq.ParquetFile(base/'cases.parquet').iter_batches(columns=COLUMNS, batch_size=8192):
                q,t=stat_batch(chunk)
                loss.append(q)
                task.append(t)
            cf = pd.concat(loss,ignore_index=True)
            del loss
            if len(cf) != c['case_rows']:
                raise ValueError(f'shard {base} row count differs from verified case ledger')
            parts.append(collapse_cases(cf, d))
            # Collapse draw-level task rows before suite-wide aggregation.
            task_parts.append(task_rows(pd.concat(task,ignore_index=True),d))
            del task, cf
            log = read_gzip(base/'fits.json.gz')
            cost.append({'suite': s, 'fold': fol, 'shard': c,
                         'fit_search_score_seconds': {r:l['elapsed_sec'] for r,l in log.items()}})
            def panel_task(xs):
                return [d['tasks'][i] for i in xs]
            for reg, log_ in log.items():
                ref = next(iter(log_['reference'].values()))
                ref_scope = next(iter(log_['reference']))
                for key, sel in log_['selection'].items():
                    if key.rsplit('/', 1)[0] != ref_scope:
                        continue
                    arms = sel['paths']
                    k = d['primary_k']
                    a, b, c0 = [set(arms[m][k]) for m in ['XF-RISK',ref['chosen'],'AOPT-GAUSS']]
                    panels.append({'suite': s, 'fold': fol, 'regime': reg, 'selection_region': sel['region'],
                        'train_ref': ref['chosen'], 'train_ref_nested_rows': len(ref['validation_rows']),
                        'train_ref_nested_families': ref['paired_families'],
                        'train_ref_nested_rmse_pp': {m:PP*np.sqrt(v) for m,v in ref['cv_mse'].items()},
                        'candidate_rank': sel['lr_placement']['candidate_effective_rank'],
                        'lr_dlog': sel['lr_placement']['ridge_d_log_increments'], 'final_decoder': log_['decoders'][ref_scope],
                        'panels': {m: [panel_task(q) for q in vals] for m,vals in arms.items()},
                        'portfolio_exact': [c['exact'] for c in sel['portfolios']],
                        'portfolio_size': [len(c['subsets']) for c in sel['portfolios']],
                        'gauss_greedy_trace_regret_pp2_sum': [PP2*c['nominal_greedy_trace_regret'] for c in sel['portfolios']],
                        'joint_with_ref': panel_task(sorted(set(range(len(d['tasks'])))-(a|b))) if sel['region']=='complement' else None,
                        'joint_with_aopt': panel_task(sorted(set(range(len(d['tasks'])))-(a|c0))) if sel['region']=='complement' else None})
    z = pd.concat(parts,ignore_index=True)
    ts = pd.concat(task_parts,ignore_index=True)
    return z, ts, cost, panels, designs, meta


@lru_cache(maxsize=64)
def sampling(ids):
    n = len(ids)
    if n < 2:
        return None
    rng = np.random.default_rng(token('saved-fit-family-bootstrap', *ids))
    return rng.multinomial(n, np.full(n,1/n), size=NBOOT)/n


def boot_components(fam, arm):
    a = np.ascontiguousarray(arm, dtype=float)
    w = sampling(tuple(fam))
    if w is None:
        return np.full((NBOOT,)+a.shape[1:],np.nan)
    return w@a


def bounds(x):
    finite = np.isfinite(x)
    return tuple(map(float,np.quantile(x[finite],[.025,.975]))) if finite.any() else (np.nan,np.nan)


def agg_task(ft, designs):
    result = ft.groupby(['suite','regime','method','k','target'],sort=True,observed=True).agg(
        squared_error=('se','mean'), abs_error=('ae','mean'), scored_families=('se','count'),
        expected_families=('expected_rows','size'), scored_rows=('scored_rows','sum'), expected_rows=('expected_rows','sum'),
        target_attempt=('target_attempt','sum'), target_probe_ok=('target_probe_ok','sum'),
        target_recorded=('target_recorded','sum'), target_scored=('target_scored','sum')).reset_index()
    result['task'] = [designs[s]['tasks'][t] for s,t in zip(result.suite,result.target)]
    result['rmse_pp'] = PP*np.sqrt(result.pop('squared_error'))
    result['mae_pp'] = PP*result.pop('abs_error')
    return result


def curves(z):
    all_curves, thresholds, decomp = [], [], []
    for (s,reg,arm), data in z.groupby(['suite','regime','method'],sort=True,observed=True):
        fam_sets, xx, ix = [], [], []
        for k, v in data.groupby('k',sort=True,observed=True):
            g = v.groupby('family',sort=True,observed=True)
            fam = g[['se','ae','raw_se','nominal','mean_se','mean_se_B','mse_lower','mse_upper']].mean()
            f = fam[fam['se'].notna()]
            mu = fam.mean()
            loss = PP*np.sqrt(mu.se)
            samps = PP*np.sqrt(boot_components(tuple(f.index), f['se']))
            lo, hi = bounds(samps)
            coverage = v['probe_ok']/v['n_attempt']
            use = v['se'].notna()
            fam_sets.append(tuple(f.index)); xx.append(samps); ix.append((k,loss))
            result = {'suite':s, 'regime':reg, 'method':arm, 'k':int(k), 'rmse_pp':loss,
                      'point_lower_pp':lo, 'point_upper_pp':hi, 'sim_lower_pp':np.nan, 'sim_upper_pp':np.nan,
                      'family_mse_pp2':PP2*mu.se, 'model_rmse_pp':PP*np.sqrt(v.se.mean()), 'family_mae_pp':PP*mu.ae,
                      'mean_anchor_pp_same_targets': PP*np.sqrt(mu.mean_se),
                      'nominal_unclipped_rmse_pp':PP*np.sqrt(mu.nominal), 'empirical_unclipped_rmse_pp':PP*np.sqrt(mu.raw_se),
                      'partial_mse_lower_pp2':PP2*mu.mse_lower, 'partial_mse_upper_pp2':PP2*mu.mse_upper,
                      'partial_rmse_lower_pp':PP*np.sqrt(mu.mse_lower), 'partial_rmse_upper_pp':PP*np.sqrt(mu.mse_upper),
                      'eligible_rows':len(v), 'eligible_families':len(fam), 'scored_rows':int(use.sum()),
                      'scored_families':len(f), 'probe_available_rows':int((v.probe_ok>0).sum()),
                      'attempted_cases':int(v.n_attempt.sum()), 'probe_available_cases':int(v.probe_ok.sum()),
                      'scored_cases':int(v.has_score.sum()), 'scored_target_cells':int(v.n_scored.sum()),
                      'expected_target_cells':int(v.n_target.sum()), 'recorded_target_cells_all_attempts':int(v.n_recorded.sum()),
                      'family_macro_exact_k_coverage':coverage.groupby(v.family).mean().mean(),
                      'row_micro_exact_k_coverage':v.probe_ok.sum()/v.n_attempt.sum()}
            if reg in ('deploy','thin-intact','thin-uniform','thin-category','siblings-with','siblings-without','coarse'):
                cf = g[['composition','prediction_gain','total_gain','mean_se_B','mean_se','se']].mean().dropna()
                cols = {'composition':'composition_effect_pp2','prediction_gain':'prediction_gain_pp2','total_gain':'total_gain_pp2',
                        'mean_se_B':'full_anchor_mse_pp2','mean_se':'same_target_anchor_mse_pp2','se':'policy_mse_pp2'}
                byb = PP2*boot_components(tuple(cf.index),cf[list(cols)].to_numpy())
                values = {}
                for j,(col,key) in enumerate(cols.items()):
                    l,h=bounds(byb[:,j]); values.update({key:PP2*cf[col].mean(),key+'_lo':l,key+'_hi':h})
                decomp.append({'suite':s,'regime':reg,'method':arm,'k':k,'scored_families':len(cf),'scored_rows':int(use.sum()),**values})
            all_curves.append(result)
        if reg != 'deploy' or arm not in ('XF-RISK','TRAIN-REF'):
            continue
        # No gaps, changing families, or missing predictions are accepted for a certification curve.
        if len(set(fam_sets)) != 1 or len(fam_sets[0]) < 2:
            continue
        a = np.array(xx).T
        center = np.array([x[1] for x in ix])
        sd = a.std(axis=0,ddof=1)
        zmax = np.max(np.divide(np.abs(a-center), sd, out=np.zeros_like(a), where=sd>0.),axis=1)
        crit = np.quantile(zmax,.95)
        lower, upper = np.maximum(0.,center-crit*sd),center+crit*sd
        for r, l, h in zip(all_curves[-len(ix):],lower,upper):
            r.update(sim_lower_pp=l,sim_upper_pp=h)
        for e in (1.,2.,5.):
            first_point = next((int(i[0]) for j,i in enumerate(ix) if center[j]<=e), None)
            first_supported = next((int(i[0]) for j,i in enumerate(ix) if upper[j]<=e), None)
            label = 'supported_crossing' if first_supported is not None else 'not_achieved_in_tested_range' if np.all(lower>e) else 'unresolved'
            thresholds.append({'suite':s,'method':arm,'tolerance_pp':e,'first_point_k':first_point,
                               'first_supported_k':first_supported,'decision':label,'family_count':len(fam_sets[0]),
                               'tested_k':[int(q[0]) for q in ix],'critical_max_abs_standardized':float(crit),
                               'max_k_point_pp':center[-1], 'max_k_upper_pp':upper[-1], 'min_point_pp':center.min()})
    return all_curves, thresholds, decomp


def paired(a,b, label, arm_a, arm_b, suite, reg_a, reg_b, k, design):
    cols = ['fold','row','family','se','ae','mean_se','n_scored','composition','prediction_gain','total_gain']
    a0,b0 = len(a),len(b)
    av,bv = int(a.se.notna().sum()),int(b.se.notna().sum())
    p = a[cols].merge(b[cols],on=['fold','row','family'],suffixes=('_a','_b'),validate='one_to_one')
    joined = p.dropna(subset=['se_a','se_b'])
    v = joined.groupby('family',sort=True,observed=True).mean(numeric_only=True)
    f = tuple(v.index)
    m = v.mean()
    bs = boot_components(f,v[['se_a','se_b']])
    delta_draw = PP*(np.sqrt(bs[:,1])-np.sqrt(bs[:,0]))
    lo,hi = bounds(delta_draw)
    est = PP*(np.sqrt(m.se_b)-np.sqrt(m.se_a))
    sde = float(np.nanstd(delta_draw,ddof=1)) if len(f)>=2 else np.nan
    practical = 'supports_gt_0_5_pp' if lo>.5 else 'rules_out_gt_0_5_pp' if hi<.5 else 'unresolved'
    ss = {'contrast_id':label,'suite':suite,'regime_a':reg_a,'regime_b':reg_b,'method_a':arm_a,'method_b':arm_b,
          'k':int(k),'delta_b_minus_a_pp':est,'lower_pp':lo,'upper_pp':hi,'bootstrap_sd_pp':sde,
          'rmse_a_pp':PP*np.sqrt(m.se_a),'rmse_b_pp':PP*np.sqrt(m.se_b),
          'mean_anchor_a_pp':PP*np.sqrt(m.mean_se_a),'mean_anchor_b_pp':PP*np.sqrt(m.mean_se_b),
          'eligible_a':a0,'eligible_b':b0,'available_a':av,'available_b':bv,'rows_matched':len(p),
          'paired_rows':len(joined),'paired_families':len(v),'folds_represented':joined.fold.nunique(),
          'paired_target_cells_a':int(joined['n_scored_a'].sum()),'paired_target_cells_b':int(joined['n_scored_b'].sum()),
          'margin':.5 if label=='C-PRED' else None,'practical_decision':practical if label=='C-PRED' else None}
    if reg_a in ('deploy','thin-intact','thin-uniform','thin-category','siblings-with','siblings-without','coarse') and reg_a==reg_b:
        for key in ('composition','prediction_gain','total_gain'):
            ss[key+'_a_minus_b_pp2'] = PP2*(m[key+'_a']-m[key+'_b'])
    fam_records = []
    for ff, vv in v.iterrows():
        n=int((joined.family==ff).sum())
        fam_records.append({'contrast_id':label,'suite':suite,'regime_a':reg_a,'regime_b':reg_b,'method_a':arm_a,'method_b':arm_b,
                            'k':int(k),'family':ff,'n_rows':n,'mse_a_pp2':PP2*vv.se_a,'mse_b_pp2':PP2*vv.se_b})
    return ss, fam_records


def all_pairs(z, designs):
    idx = {key: v for key,v in z.groupby(['suite','regime','method','k'],sort=True,observed=True)}
    results, families = [], []
    for suite,d in designs.items():
        k0 = d['primary_k']
        regs = ('deploy','audit','coarse','sparse','thin-intact','thin-uniform','thin-category','siblings-without','siblings-with') if suite=='mteb' else ('deploy','audit','coarse','resolved-deploy','resolved-refit')
        specs = [(label,reg,reg,'XF-RISK',b,[k0]) for label,reg,b in (
            ('C-PRED','deploy','TRAIN-REF'),('C-JOINT','joint-trainref','TRAIN-REF'),('C-JOINT-AOPT','joint-aopt','AOPT-GAUSS'),
            ('C-FIXED','audit','AOPT-GAUSS'))]
        for reg in regs:
            for b in ('TRAIN-REF','AOPT-GAUSS','AOPT-PORT','CV-PORTFOLIO','LR-QR','RANDOM-GAUSS','XF-ROW'):
                specs.append(('selector_or_package',reg,reg,'XF-RISK',b,range(d['max_k']+1)))
            specs.append(('matched_portfolio_criterion',reg,reg,'CV-PORTFOLIO','AOPT-PORT',range(d['max_k']+1)))
        for arm in ('TRAIN-REF','AOPT-GAUSS','AOPT-PORT','CV-PORTFOLIO','LR-QR','RANDOM-GAUSS','XF-ROW','XF-RISK','MEAN'):
            if suite=='mteb':
                for reg in ('thin-uniform','thin-category'):
                    specs.append(('matched_thinning','thin-intact',reg,arm,arm,range(d['max_k']+1)))
                specs.append(('matched_siblings','siblings-with','siblings-without',arm,arm,range(d['max_k']+1)))
            else:
                specs.append(('resolved_history_refit','resolved-refit','resolved-deploy',arm,arm,[0] if arm=='MEAN' else [k0]))
        for label,ra,rb,a,b,ks in specs:
            for k in ks:
                ka,kb=(suite,ra,a,k),(suite,rb,b,k)
                if ka not in idx or kb not in idx:
                    continue
                cell, contributions = paired(idx[ka],idx[kb], label, a,b,suite,ra,rb,k,d)
                results.append(cell)
                families.extend(contributions)
    return results, families


def stress_interactions(z, designs):
    """Four-arm paired change in practical reference-minus-XF RMSE gap."""
    results, contributions = [], []
    for suite, d in designs.items():
        z0 = z[z.suite==suite]
        options = [('thin-intact','thin-uniform'),('thin-intact','thin-category'),('siblings-without','siblings-with')] if suite=='mteb' else [('resolved-deploy','resolved-refit')]
        for base, changed in options:
            for k in range(d['max_k']+1):
                sample = z0[(z0.k==k)&(z0.regime.isin([base,changed]))&z0.method.isin(['XF-RISK','TRAIN-REF'])]
                if sample.empty:
                    continue
                labels = pd.MultiIndex.from_tuples([(reg,method) for reg in (base,changed) for method in ('XF-RISK','TRAIN-REF')],names=['regime','method'])
                rows=sample.pivot(index=['family','fold','row'],columns=['regime','method'],values='se').reindex(columns=labels).dropna()
                fam=rows.groupby(level='family').mean()
                if fam.empty:
                    continue
                boot=PP*np.sqrt(boot_components(tuple(fam.index),fam.to_numpy()))
                center=PP*np.sqrt(fam.mean().to_numpy())
                delta=(boot[:,3]-boot[:,2])-(boot[:,1]-boot[:,0])
                lower,upper=bounds(delta)
                a=center[1]-center[0]; b=center[3]-center[2]
                results.append({'suite':suite,'k':k,'intact_or_denied':base,'changed_history':changed,'paired_families':len(fam),
                                'paired_rows':len(rows),'rmse_gap_intact_or_denied_pp':a,'rmse_gap_changed_pp':b,
                                'changed_minus_intact_or_denied_gap_pp':b-a,'lower_pp':lower,'upper_pp':upper})
                for name,v in zip(fam.index,fam.to_numpy()):
                    contributions.append({'suite':suite,'k':k,'intact_or_denied':base,'changed_history':changed,'family':name,
                                          'base_xf_mse_pp2':PP2*v[0],'base_ref_mse_pp2':PP2*v[1],
                                          'changed_xf_mse_pp2':PP2*v[2],'changed_ref_mse_pp2':PP2*v[3]})
    return results, contributions


def endpoint_counts(z, out, designs):
    m = z[(z.suite=='mteb') & (z.regime=='sparse') & (z.k==designs['mteb']['primary_k']) &
          z.method.isin(['XF-RISK','TRAIN-REF'])]
    d = m[['family','row','method','probe_ok','n_attempt']].copy()
    for _,g in d.groupby('family',sort=True):
        a,b=[set(g[g.method==p].row) for p in ['XF-RISK','TRAIN-REF']]
        if a != b or not (g.n_attempt==1).all():
            raise ValueError('sparse count paired denominator IDs differ')
    e = d.groupby(['family','method'],sort=True).agg(numerator=('probe_ok','sum'),denominator=('n_attempt','sum')).reset_index()
    e = e.rename(columns={'family':'block_id'})
    e['status']='ok'
    e['stratum']='MTEB-sparse-exact-k'
    e[['stratum','block_id','method','status','numerator','denominator']].to_csv(out/'sparse_count_endpoint.csv',index=False)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--design',type=Path,default=Path('data/design'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    z,ft,cost,panels,designs,meta=load(a.input,a.design)
    print(f'Loaded validated production set: {len(z)} row×policy×budget×regime summaries',flush=True)
    z.sort_values(IDX).to_parquet(a.out/'row_losses.parquet',index=False,compression='zstd')
    task = agg_task(ft,designs)
    task.to_parquet(a.out/'task_summary.parquet',index=False,compression='zstd')
    cs,ts,dc=curves(z)
    pairs,fam=all_pairs(z,designs)
    interactions, four_arms = stress_interactions(z,designs)
    pd.DataFrame(fam).to_parquet(a.out/'paired_family_losses.parquet',index=False,compression='zstd')
    pd.DataFrame(four_arms).to_parquet(a.out/'stress_family_losses.parquet',index=False,compression='zstd')
    for name, values in [('curves',cs),('thresholds',ts),('mse_decomposition',dc),('contrasts',pairs),('stress_interactions',interactions),('timing',cost),('panels',panels)]:
        dump(a.out/(name+'.json'), clean_json(values))
    endpoint_counts(z,a.out,designs)
    dump(a.out/'summary_provenance.json',{'fingerprint':meta['fingerprint'],'reducer_sha256':sha256(Path(__file__)),
                                         'bootstrap_draws':NBOOT,'sources':'validated production split shards only',
                                         'outputs':{p.name:sha256(p) for p in sorted(a.out.iterdir()) if p.name!='summary_provenance.json'}})


if __name__=='__main__':
    main()
