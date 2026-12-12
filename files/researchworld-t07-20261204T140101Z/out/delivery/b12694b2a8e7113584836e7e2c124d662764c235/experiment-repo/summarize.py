"""Aggregate fitted panel artifacts into paper-facing numbers and support diagnostics."""
from __future__ import annotations

import os
for flag in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[flag] = '1'

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from allocation_stats import allocation_effects
from dataio import OPEN, HELM, load_scores
from scorestats import (FAIR, ENDPOINTS, PRIMARY, correlations, draw_averaged_contrast, group_weighted_values,
                        load_panel, mc95, mean_or_nan, perturbation_interval, primary_inference)

COVER = {'publisher':OPEN, 'name_random':OPEN, 'row_random':HELM, 'lineage':OPEN,
         'sibling_absent':OPEN, 'sibling_present':OPEN}
BUDGETS = {'publisher':(16,32,64), 'name_random':(16,32,64), 'row_random':(16,32,64),
           'lineage':(32,), 'sibling_absent':(32,), 'sibling_present':(32,)}
CONTROLS = [
    ('estimation_same_acquisitions', 'audit_joint','pirt_same_items'),
    ('power_tuned_vs_0', 'audit_joint','audit_lambda0'),
    ('power_tuned_vs_1', 'audit_joint','audit_lambda1'),
    ('core_calibration_cost', 'audit_core_prop_lambda1','audit_nocore_source_mean'),
    ('nocore_rectification', 'audit_nocore_source_mean','stratified'),
    ('fine_joint_vs_score', 'audit_joint','audit_score'),
    ('fine_joint_vs_proportional', 'audit_joint','audit_prop'),
    ('coarse_joint_vs_score', 'audit_coarse_joint','audit_coarse_score'),
    ('coarse_joint_vs_proportional', 'audit_coarse_joint','audit_coarse_prop'),
    ('shared_vs_independent', 'audit_joint','audit_independent'),
]


def scalar(v):
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float) and not np.isfinite(v):
        return None
    return v


def safe_json(v):
    if isinstance(v, dict):
        return {str(k):safe_json(x) for k,x in v.items()}
    if isinstance(v, (np.ndarray, list, tuple)):
        return [safe_json(x) for x in v]
    return scalar(v)


def write_csv(file, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with file.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k:scalar(v) for k,v in row.items()} for row in rows)


def panel_metric_draws(panel, name, draws):
    x = panel.predictions(name, draws)
    e = x-panel.truth
    near = panel.near_losses(name, draws)
    spearman, kendall = correlations(panel.totals, x)
    return dict(sq_score_error=np.square(e).sum(axis=1), abs_score_error=np.abs(e).sum(axis=1),
                near_loss=near.sum(axis=1)/2, near_ties=(near==1).sum(axis=1),
                near_reversals=(near==2).sum(axis=1), spearman=spearman, kendall=kendall,
                below_zero=(x<0).sum(axis=1), above_one=(x>1).sum(axis=1))


def metrics(ps, name, draws, draw_writer):
    pms = [panel_metric_draws(p,name,draws) for p in ps]
    for panel, d in zip(ps,pms):
        randomized = len(panel.pred[name]) > 1
        for j in range(len(d['spearman'])):
            row = dict(regime=panel.regime, benchmark=panel.benchmark, budget=panel.budget, fold=panel.fold,
                       method=name, draw=j if randomized else -1, n_rows=len(panel.target), n_pairs=panel.n_pairs,
                       n_exact_truth_ties=panel.exact_truth_ties)
            draw_writer.writerow({**row, **{k:scalar(v[j]) for k,v in d.items()}})
    n_rows = sum(len(p.target) for p in ps)
    n_pairs = sum(p.n_pairs for p in ps)
    defined_pairs = [i for i,p in enumerate(ps) if p.n_pairs]
    near_panel_equal = mean_or_nan([pms[i]['near_loss'].mean()/ps[i].n_pairs for i in defined_pairs])
    nd = [len(p['spearman']) for p in pms]
    return dict(rmse_pp=100*np.sqrt(sum(t['sq_score_error'].mean() for t in pms)/n_rows),
                mae_pp=100*sum(t['abs_score_error'].mean() for t in pms)/n_rows,
                near_error_pp=100*sum(t['near_loss'].mean() for t in pms)/n_pairs if n_pairs else np.nan,
                near_panel_equal_error_pp=100*near_panel_equal,
                n_rows=n_rows, n_pairs=n_pairs, n_panels=len(ps), n_near_panels=len(defined_pairs),
                n_exact_truth_ties=sum(p.exact_truth_ties for p in ps),
                pred_near_tie_pct=100*sum(t['near_ties'].mean() for t in pms)/n_pairs if n_pairs else np.nan,
                reversal_pct=100*sum(t['near_reversals'].mean() for t in pms)/n_pairs if n_pairs else np.nan,
                spearman=mean_or_nan([mean_or_nan(t['spearman']) for t in pms]),
                kendall=mean_or_nan([mean_or_nan(t['kendall']) for t in pms]),
                n_spearman_undefined=sum(np.isnan(t['spearman']).sum() for t in pms),
                n_kendall_undefined=sum(np.isnan(t['kendall']).sum() for t in pms),
                n_spearman_undefined_panels=sum(np.isnan(t['spearman']).all() for t in pms),
                n_kendall_undefined_panels=sum(np.isnan(t['kendall']).all() for t in pms),
                n_evaluated_panel_draws=sum(nd), draws=max(nd),
                prediction_below_zero_pct=100*sum(t['below_zero'].mean() for t in pms)/n_rows,
                prediction_above_one_pct=100*sum(t['above_one'].mean() for t in pms)/n_rows)


def mechanism_rows(ps, draws):
    variants = sorted(ps[0].design['audit_designs'])
    for m in variants:
        for endpoint in ('score','near_gap'):
            result = {k:[] for k in ('core_bias2_pp2','exact_audit_var_pp2','independent_var_pp2','empirical_var_pp2',
                                      'empirical_mse_pp2','no_cancellation_bias2_pp2','mean_covariance_pp2',
                                      'conditional_variance_beats_bias2_pct','positive_covariance_pct','order_error_pp')}
            for p in ps:
                prefix = p.mechanism
                isgap = endpoint == 'near_gap'
                near = p.near_losses(m,draws)
                pp = p.scores(m,draws)
                row_bias = prefix['row_score_bias']
                if isgap:
                    err = pp[:,p.ii]-pp[:,p.jj]
                    var_shared = prefix[m+'__gap_variance']
                    var_ind = prefix[m+'__gap_independent_variance']
                    cov = prefix[m+'__gap_covariance']
                    bias2 = np.square(prefix['pair_gap_bias'])
                    result['no_cancellation_bias2_pp2'].append(10_000*(row_bias[p.ii]**2+row_bias[p.jj]**2))
                    result['mean_covariance_pp2'].append(10_000*cov)
                    result['positive_covariance_pct'].append(100*(cov>0))
                    result['order_error_pp'].append(50*near.mean(axis=0))
                else:
                    err = pp
                    var_ind = var_shared = prefix[m+'__score_variance']
                    bias2 = np.square(row_bias)
                exact = var_ind if m=='audit_independent' else var_shared
                result['core_bias2_pp2'].append(10_000*bias2)
                result['exact_audit_var_pp2'].append(10_000*exact)
                result['independent_var_pp2'].append(10_000*var_ind)
                result['empirical_var_pp2'].append(10_000*err.var(axis=0, ddof=1))
                result['empirical_mse_pp2'].append(10_000*np.square(err).mean(axis=0))
                result['conditional_variance_beats_bias2_pct'].append(100*(exact<bias2))
            yield dict(method=m,endpoint=endpoint,n_cases=sum(len(x) for x in result['core_bias2_pp2']),
                       draws=draws, **{k:mean_or_nan(np.concatenate(v)) if v else np.nan for k,v in result.items()})


def allocations(ps):
    for p in ps:
        d = p.design
        for desc, stub in [('fine','audit_'),('coarse','audit_coarse_')]:
            rows = d['audit_designs']
            if stub+'joint' not in rows:
                continue
            j, s, a = (np.array(rows[stub+k]['counts']) for k in ('joint','score','prop'))
            yield dict(fold=p.fold, resolution=desc, core_size=d['core_size'], power=d['power'], h=len(j),
                       free_slots=rows[stub+'joint']['free_slots'], moved_joint_score=int(np.abs(j-s).sum()//2),
                       moved_joint_prop=int(np.abs(j-a).sum()//2), counts_joint=json.dumps(j.tolist()),
                       counts_score=json.dumps(s.tolist()), counts_prop=json.dumps(a.tolist()),
                       sizes=json.dumps(rows[stub+'joint']['sizes']))


def conditional_comparisons(by_bm, draws, regime):
    splits = [{k:v} for k,v in by_bm.items()] if regime=='row_random' else [by_bm]
    for bms in splits:
        boot = group_weighted_values(bms, FAIR, draws, n_boot=2000, group_key=('secondary',regime,list(bms)))
        for alt in FAIR[1:]:
            macro, ds, supports = draw_averaged_contrast(bms, 'audit_joint', alt, draws)
            if len(bms)>1:
                ds['MACRO'] = macro
                supports['MACRO'] = tuple(sum(x[i] for x in supports.values()) for i in range(3))
            for bm, point in ds.items():
                vals = boot[bm]['audit_joint']-boot[bm][alt]
                iv = perturbation_interval(vals, (.025,.975))
                for j, endpoint in enumerate(ENDPOINTS):
                    yield dict(regime=regime, benchmark=bm, budget=32, method_a='audit_joint',method_b=alt,
                               endpoint=endpoint,estimate_pp=point[j],lo_pp=iv[j,0],hi_pp=iv[j,1],draws=draws,
                               n_rows=supports[bm][0],n_pairs=supports[bm][1],n_near_panels=supports[bm][2],
                               n_cluster_weights=2000)


def control_intervals(by_bm, draws, regime, budget):
    splits = [{k:v} for k,v in by_bm.items()] if regime=='row_random' else [by_bm]
    for bms in splits:
        common = next(iter(bms.values()))[0].pred
        ks = [(name,a,b) for name,a,b in CONTROLS if a in common and b in common]
        methods = tuple(dict.fromkeys(k for _,a,b in ks for k in (a,b)))
        boot = group_weighted_values(bms, methods, draws, n_boot=2000, group_key=('controls',regime,list(bms)))
        for name,a,b in ks:
            macro, ds, support = draw_averaged_contrast(bms,a,b,draws)
            jk,jb,_ = draw_averaged_contrast(bms,a,b,draws,leave_one=True)
            if len(bms)>1:
                ds['MACRO'],jb['MACRO'] = macro,jk
                support['MACRO'] = tuple(sum(x[i] for x in support.values()) for i in range(3))
            for bm, point in ds.items():
                half = mc95(jb[bm])
                iv = perturbation_interval(boot[bm][a]-boot[bm][b],(.025,.975))
                for j,endpoint in enumerate(ENDPOINTS):
                    yield dict(regime=regime,benchmark=bm,budget=budget,contrast=name,method_a=a,method_b=b,
                               endpoint=endpoint,estimate_pp=point[j],lo_pp=iv[j,0],hi_pp=iv[j,1],mc_half_pp=half[j],
                               n_rows=support[bm][0],n_pairs=support[bm][1],n_near_panels=support[bm][2],draws=draws)


def common_rank(ps, alternative, draws):
    names = ('audit_joint', alternative)
    rows = []
    for p in ps:
        a,b = [correlations(p.totals, p.predictions(k,draws)) for k in names]
        for j,k in enumerate(('spearman','kendall')):
            both = np.isfinite(a[j]) & np.isfinite(b[j])
            rows.append(dict(fold=p.fold,endpoint=k,n_common_defined=int(both.sum()),
                             n_possible=max(len(a[j]),len(b[j])),delta=float(mean_or_nan((a[j]-b[j])[both]))))
    return rows


def identity_sensitivity(by_bm, draws):
    rows = []
    for bm, ps in by_bm.items():
        counts = Counter(n for p in ps for n in p.name)
        a,b = PRIMARY
        mse_a = mse_b = nr = 0.
        pair_sum = pair_n = 0.
        panels = []
        for p in ps:
            w = np.array([1/counts[n] for n in p.name])
            pair_w = w[p.ii]*w[p.jj]*(p.name[p.ii]!=p.name[p.jj])
            mse_a += np.square(p.scores(a,draws)).mean(axis=0) @ w
            mse_b += np.square(p.scores(b,draws)).mean(axis=0) @ w
            nr += w.sum()
            tmp = (p.near_losses(a,draws).mean(axis=0)-p.near_losses(b,draws).mean(axis=0))/2
            pair_sum += tmp @ pair_w
            pair_n += pair_w.sum()
            if p.n_pairs:
                panels.append(tmp.mean())
        rows.append(dict(regime=ps[0].regime, budget=32, benchmark=bm, n_names=len(counts),
                         name_equal_rmse_delta_pp=100*(np.sqrt(mse_a/nr)-np.sqrt(mse_b/nr)),
                         name_equal_near_delta_pp=100*pair_sum/pair_n if pair_n else np.nan,
                         panel_equal_near_delta_pp=100*mean_or_nan(panels)))
    rows.append(dict(regime=rows[0]['regime'],budget=32,benchmark='MACRO',n_names=sum(x['n_names'] for x in rows),
                     **{k:mean_or_nan([x[k] for x in rows]) for k in ('name_equal_rmse_delta_pp',
                         'name_equal_near_delta_pp','panel_equal_near_delta_pp')}))
    return rows


def sibling_intervals(absent,present,draws):
    # Identical target cases/groups in both arms: use the same linked group weights.
    xa = group_weighted_values(absent, FAIR, draws, n_boot=2000, group_key='sibling-matched')
    xp = group_weighted_values(present, FAIR, draws, n_boot=2000, group_key='sibling-matched')
    intervals = {}
    for bm in xa:
        intervals[bm] = {}
        for method in FAIR:
            intervals[bm][method] = perturbation_interval(xp[bm][method]-xa[bm][method],(.025,.975))
        a,gp = PRIMARY
        interaction = xp[bm][a]-xa[bm][a] - (xp[bm][gp]-xa[bm][gp])
        intervals[bm]['difference_in_differences_audit_minus_gpirt'] = perturbation_interval(interaction,(.025,.975))
    return intervals


def sibling_comparison(absent, present, draws):
    rows = []
    for bm,a in absent.items():
        b = present[bm]
        for pa,pb in zip(a,b):
            if not (np.array_equal(pa.target,pb.target) and np.array_equal(pa.totals,pb.totals) and len(pa.source)==len(pb.source)):
                raise ValueError('sibling comparison is not matched')
        n = sum(len(pa.target) for pa in a)
        q = sum(pa.n_pairs for pa in a)
        replaced = sum(len(np.setdiff1d(pa.source,pb.source)) for pa,pb in zip(a,b))
        gap_delta = []
        for method in FAIR:
            xa, xb = [], []
            for panels in (a,b):
                mse = sum(np.square(p.scores(method,draws)).mean(axis=0).sum() for p in panels)/n
                near = sum(p.near_losses(method,draws).mean(axis=0).sum()/2 for p in panels)/q if q else np.nan
                (xa if panels is a else xb).extend([100*np.sqrt(mse),100*near])
            delta = np.array(xb)-xa
            rows.append(dict(benchmark=bm, method=method, n_rows=n,n_pairs=q, n_swapped_source_row_appearances=replaced,
                             absent_rmse_pp=xa[0],present_rmse_pp=xb[0],delta_rmse_pp=delta[0],
                             absent_near_error_pp=xa[1],present_near_error_pp=xb[1],delta_near_error_pp=delta[1]))
            if method in PRIMARY:
                gap_delta.append(delta)
        interaction = gap_delta[0]-gap_delta[1]
        rows.append(dict(benchmark=bm,method='difference_in_differences_audit_minus_gpirt', n_rows=n,n_pairs=q,
                         n_swapped_source_row_appearances=replaced,delta_rmse_pp=interaction[0],delta_near_error_pp=interaction[1]))
    rows += macro_rows(rows, ('method',), counts={'n_rows','n_pairs','n_swapped_source_row_appearances'})
    intervals = sibling_intervals(absent,present,draws)
    for row in rows:
        ds = intervals[row['benchmark']][row['method']]
        row.update(lo_rmse_pp=ds[0,0],hi_rmse_pp=ds[0,1],lo_near_error_pp=ds[1,0],hi_near_error_pp=ds[1,1])
    return rows


def macro_rows(rows, by, counts=frozenset()):
    keys = list(dict.fromkeys(tuple(x[k] for k in by) for x in rows))
    ans = []
    for key in keys:
        local = [x for x in rows if tuple(x[k] for k in by)==key]
        out = dict(benchmark='MACRO', **dict(zip(by,key)), n_benchmarks=len(local))
        for k,name in local[0].items():
            if k in out or isinstance(name, str) or name is None:
                continue
            if k=='draws':
                out[k] = max(x[k] for x in local)
                continue
            vals = np.array([x.get(k,np.nan) for x in local])
            out[k] = np.nansum(vals) if k in counts else mean_or_nan(vals)
            if k in ('near_error_pp','order_error_pp'):
                out['n_defined_near_benchmarks'] = int(np.isfinite(vals).sum())
        if all('n_pairs' in x for x in local):
            out['near_benchmarks'] = ';'.join(x['benchmark'] for x in local if x['n_pairs'])
        ans.append(out)
    return ans


def coverage_rows(raw, inventory):
    out = []
    for bm, o in inventory.items():
        y = load_scores(raw,bm)
        ncols = y.sum(axis=0)
        names = Counter(r['name'] for r in o['rows'])
        publ = Counter(r['publisher'] for r in o['rows'] if r['publisher'])
        out.append(dict(benchmark=bm, suite='Open LLM' if bm in OPEN else 'HELM', n_rows=len(y),n_items=y.shape[1],
                        n_names=len(names) if bm in OPEN else None,
                        n_repeat_ids=sum(n>1 for n in names.values()) if bm in OPEN else None,
                        n_excess_rows=sum(n-1 for n in names.values()) if bm in OPEN else None,
                        n_publishers=len(publ) if publ else None,
                        largest_publisher=publ.most_common(1)[0][0] if publ else '',
                        largest_publisher_rows=max(publ.values()) if publ else None,
                        all_hard_items=int((ncols==0).sum()),all_easy_items=int((ncols==len(y)).sum()),
                        full_score_min_pp=100*y.mean(axis=1).min(),full_score_max_pp=100*y.mean(axis=1).max()))
    return out


def fit_diagnostics(case_root, regimes):
    records, failures = [], []
    for regime in regimes:
        for bm in COVER[regime]:
            for fold in range(5):
                path = case_root / regime / bm / f'fold{fold}'
                d = json.loads((path/'fit.json').read_text())
                for entry in d['fits']:
                    records.append(dict(regime=regime, benchmark=bm, fold=fold,fit_fold=entry['fold'], dim=entry['dim'],
                                        ability_penalty=d['ability_penalty'] if entry['fold']=='outer' else None,
                                        iterations=entry['iterations'],function_calls=entry['function_calls'],
                                        converged=entry['converged'],message=entry['message'],loss=entry['loss'],
                                        gradient_inf=entry['gradient_inf'],
                                        source_fit_seconds=d['source_fit_seconds'] if entry['fold']=='outer' else None,
                                        panel_run_seconds=d['panel_run_seconds'] if entry['fold']=='outer' else None))
                text = (path/'process.log').read_text()
                if 'Warning' in text or 'Traceback' in text:
                    failures.append(dict(regime=regime,benchmark=bm,fold=fold,log=text))
    return records, failures


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases', default='work/cases')
    ap.add_argument('--design', default='work/design/inventory.json')
    ap.add_argument('--raw', default='data/raw')
    ap.add_argument('--out', default='work/summary')
    ap.add_argument('--regime', nargs='+', choices=tuple(COVER), default=list(COVER))
    a = ap.parse_args()
    root, out = Path(a.cases), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    inv = json.loads(Path(a.design).read_text())
    rows, ms, alloc, controls, comparisons, identity, correlations_all = [],[],[],[],[],[],[]
    stats, warn = fit_diagnostics(root,a.regime)
    coverage = coverage_rows(a.raw,inv)
    control_iv, allocation_iv = [], []
    primary_draws = None
    sibling = {}
    with gzip.open(out/'panel_draw_metrics.csv.gz','wt',newline='') as stream:
        cols = ('regime benchmark budget fold method draw n_rows n_pairs n_exact_truth_ties sq_score_error abs_score_error '
                'near_loss near_ties near_reversals spearman kendall below_zero above_one').split()
        writer = csv.DictWriter(stream,fieldnames=cols)
        writer.writeheader()
        for regime in a.regime:
            for budget in BUDGETS[regime]:
                by = {bm:[load_panel(root/regime/bm/f'fold{f}',bm,regime,budget,inv) for f in range(5)]
                      for bm in COVER[regime]}
                if regime=='publisher' and budget==32:
                    result, deltas = primary_inference(by)
                    primary_draws = result['draws']
                    (out/'primary.json').write_text(json.dumps(safe_json(result),indent=2,allow_nan=False)+'\n')
                    write_csv(out/'primary.csv',result['rows'])
                    write_csv(out/'publisher_deletions.csv',deltas)
                draws = primary_draws if regime=='publisher' and budget==32 else min(p.n_draws for ps in by.values() for p in ps)
                rm, mech, ctl = [], [], []
                if regime=='publisher':
                    control_iv.extend(control_intervals(by,draws,regime,budget))
                    allocation_iv.extend(allocation_effects(by,draws,budget))
                if budget==32:
                    comparisons.extend(conditional_comparisons(by,draws,regime))
                    if regime in ('publisher','name_random','lineage'):
                        identity.extend(identity_sensitivity(by,draws))
                    if regime.startswith('sibling'):
                        sibling[regime] = by
                for bm, ps in by.items():
                    tags = dict(regime=regime,benchmark=bm,budget=budget)
                    pm = {k:metrics(ps,k,draws,writer) for k in ps[0].pred}
                    rm.extend(dict(**tags,method=k,**r) for k,r in pm.items())
                    mm = {(x['method'],x['endpoint']):x for x in mechanism_rows(ps,draws)}
                    mech.extend(dict(**tags,**r) for r in mm.values())
                    alloc.extend(dict(**tags,**r) for r in allocations(ps))
                    for name,ka,kb in CONTROLS:
                        if ka not in pm or kb not in pm:
                            continue
                        var = lambda method,endpoint: mm.get((method,endpoint),{}).get('exact_audit_var_pp2',np.nan)
                        ctl.append(dict(**tags,contrast=name,method_a=ka,method_b=kb,
                                        delta_rmse_pp=pm[ka]['rmse_pp']-pm[kb]['rmse_pp'],
                                        delta_near_error_pp=pm[ka]['near_error_pp']-pm[kb]['near_error_pp'],
                                        delta_score_var_pp2=var(ka,'score')-var(kb,'score'),
                                        delta_gap_var_pp2=var(ka,'near_gap')-var(kb,'near_gap'),
                                        n_rows=pm[ka]['n_rows'],n_pairs=pm[ka]['n_pairs']))
                    if budget==32:
                        for alternative in FAIR[1:]:
                            correlations_all.extend(dict(**tags,method_a='audit_joint',method_b=alternative,**r)
                                                    for r in common_rank(ps,alternative,draws))
                rows += rm + macro_rows(rm,('regime','budget','method'),
                                        counts={k for k in rm[0] if k.startswith('n_')})
                ms += mech + macro_rows(mech,('regime','budget','method','endpoint'),counts={'n_cases'})
                controls += ctl + macro_rows(ctl,('regime','budget','contrast','method_a','method_b'),counts={'n_rows','n_pairs'})
                print(f'Summarized {regime} B={budget}, {draws} draws',flush=True)
    if len(sibling)==2:
        write_csv(out/'sibling_contrasts.csv',sibling_comparison(sibling['sibling_absent'],sibling['sibling_present'],32))
    failure_summary = dict(process_warnings=warn, completed_panels=sum(r['fit_fold']=='outer' for r in stats),
                           n_unconverged_inner=sum(r['fit_fold']!='outer' and not r['converged'] for r in stats),
                           n_unconverged_outer=sum(r['fit_fold']=='outer' and not r['converged'] for r in stats),
                           zero_near_cells=[r for r in rows if r['method']=='audit_joint' and r['n_pairs']==0],
                           fit_messages=dict(Counter(r['message'] for r in stats)))
    (out/'failure_diagnostics.json').write_text(json.dumps(safe_json(failure_summary),indent=2,allow_nan=False)+'\n')
    for name, values in [('metrics',rows),('mechanism',ms),('allocation',alloc),('control_contrasts',controls),
                         ('identity_sensitivity',identity),('comparisons',comparisons),('coverage',coverage),
                         ('fit_diagnostics',stats),('rank_common_support',correlations_all),('control_intervals',control_iv),
                         ('allocation_effects',allocation_iv)]:
        write_csv(out/(name+'.csv'),values)


if __name__ == '__main__':
    main()
