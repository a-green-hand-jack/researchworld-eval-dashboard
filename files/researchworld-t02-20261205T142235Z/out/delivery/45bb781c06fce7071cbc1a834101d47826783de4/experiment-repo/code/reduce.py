"""Validate saved trajectories and export audited case, pair, contrast and curve tables."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from endpoints import RULES, activity, one_case
from engine import CADENCE, METRICS, METRIC_INDEX as IX, STRATA, make_data
from inference import BOOT_DRAWS, BOOT_SEED, LINEAR, arm_summary, boot_mean, mean_box, paired, paired_t
from plan import gather
from run import wave

NATIVE_ENDPOINTS = (*LINEAR, 'completed', 'completed_absolute')


def verify(z):
    assert z['trace_columns'] == list(METRICS)
    sp, block, mode = [z[k] for k in ('spec','block','mode')]
    p, H, w0, w1 = (sp[k] for k in ('p','H','narrow','wide'))
    is_grouped, shuffled = mode == 'grouped', mode == 'shuffle'
    _, _, _, train, held, soils, digest = make_data(p, sp['train_n'], block,
        'grouped' if is_grouped else 'ordered', shuffled=shuffled)
    base = {f'native_{x}' for x in ((128,) if mode == 'ref' else sp['grid_widths'] if mode == 'primary' else (w0,w1))}
    if mode == 'stage':
        base = {f'native_{w0}', 'early_add'}
    if mode in ('stage','plan') and z['gate_status'] == 'eligible':
        base |= {'late_sham','late_add'}
        assert z['late_insertion_max_abs'] == 0. and z['sham_matched_checkpoints'] >= 1
    if mode == 'stage':
        assert z['early_insertion_max_abs'] == 0.
    assert set(z['arms']) == base, (mode, base, set(z['arms']))
    for name, r in z['arms'].items():
        h = H*(2 if mode == 'extension' else 1)
        assert h == r['actual_budget']
        assert digest == r['split_sha256'] and r['train_n'] == len(train) and r['held_n'] == len(held)
        assert r['strata_n'] == dict(zip(STRATA, map(len,soils)))
        width = int(name.split('_')[1]) if name.startswith('native_') else w0 if name == 'late_sham' else w1
        assert r['model_parameters'] == width*3*p+p
        last, fail = r['last_valid_update'], r['first_nonfinite_evaluation']
        assert last == h if fail is None else (last+CADENCE if last is not None else 0) == fail <= h
        assert [x[0] for x in r['rows']] == ([] if last is None else list(range(0,last+1,CADENCE)))
        a = one_case(r, h, post_gate=name.startswith('late_'), fit_only=shuffled)
        assert r['fit_event'] == a['T_F'] and r['held_event'] == a['T_G']
        for row in r['rows']:
            assert len(row) == len(METRICS) and 0 <= row[IX['train_correct']] <= len(train)
            if shuffled:
                assert row[IX['held_correct']] is None
            else:
                assert 0 <= row[IX['held_correct']] <= len(held)
                assert row[IX['held_correct']] == sum(row[IX[f'{s}_correct']] for s in STRATA)


def ext_check(zs, root, manifest):
    sp, orig = gather(root, manifest, 'primary')
    assert [z['block'] for z in zs] == [z['block'] for z in orig]
    arm_stats = defaultdict(Counter)
    joint_gain = 0
    for z, a in zip(zs, orig):
        for name, r in z['arms'].items():
            old = a['arms'][name]
            assert z['spec'] == a['spec'] and r['split_sha256'] == old['split_sha256']
            assert [x for x in r['rows'] if x[0] <= sp['H']] == old['rows']
            counts = arm_stats[name]
            counts['paths_prefix_checked'] += 1
            counts['checkpoint_rows_prefix_checked'] += len(old['rows'])
            for f,label in [('fit_event','fit'),('held_event','held')]:
                was, now = old[f], r[f]
                assert now == was if was is not None else now is None or now > sp['H']
                counts[f'new_{label}_events_after_H'] += int(was is None and now is not None)
        def joint(d):
            return all(d['arms'][k][f] is not None for k in z['arms'] for f in ('fit_event','held_event'))
        joint_gain += int(joint(z) and not joint(a))
    return {'blocks_prefix_checked':len(zs),'H':sp['H'],'extension_horizon':2*sp['H'],
            'arm_diagnostics':{k:dict(v) for k,v in sorted(arm_stats.items())},
            'new_joint_both_clocks_blocks_after_H':joint_gain}


def export_cases(zs, key):
    cases, maps, audits = [], defaultdict(dict), []
    for z in zs:
        mode, block = z['mode'], z['block']
        effective_decay = 0. if mode == 'zero' else z['spec']['weight_decay']
        audit = {f:z.get(f) for f in ('gate_status','gate_update','gate_held_accuracy','early_insertion_max_abs',
                                       'late_insertion_max_abs','sham_matched_checkpoints')}
        for arm, r in z['arms'].items():
            for rule in RULES:
                if mode in ('shuffle','stage','ref','plan') and rule != 'primary':
                    continue
                c = one_case(r,r['actual_budget'],rule,post_gate=arm.startswith('late_'), fit_only=mode == 'shuffle')
                c.update({'arm':arm,'block':block,'wave':key,'prime':z['spec']['p'],'mode':mode,'weight_decay':effective_decay,
                          'split_sha256':r['split_sha256'], 'time_origin':'common narrow fit gate' if arm.startswith('late_') else 'initialization',
                          'topology':'grouped' if mode == 'grouped' else 'ordered',
                          'targets':'shuffled training histogram' if mode == 'shuffle' else 'true modular addition',
                          'trace_file':f'{key}/{block}.json.gz'})
                if arm.startswith('late_'):
                    c.update(audit)
                maps[rule][(block,arm)] = c
                cases.append(c)
        if mode in ('stage','plan'):
            audit.update({'block':block,'wave':key})
            if z['gate_status'] == 'eligible':
                audit.update(activity(z['arms']['late_add'], maps['primary'][block,'late_sham']))
            audits.append(audit)
    return cases, maps, audits


def contrasts(zs, key, maps, audits, thresholds):
    mode = zs[0]['mode']
    ids = [z['block'] for z in zs]
    spec = zs[0]['spec']
    a, b = f'native_{spec["narrow"]}', f'native_{spec["wide"]}'
    rows, summary = [], []
    for rule, cs in maps.items():
        opts = []
        if mode in ('primary','grouped','zero','altprime','extension','plan','shuffle'):
            opts.append(('wide_minus_narrow', a, b, ('F',) if mode == 'shuffle' else NATIVE_ENDPOINTS,
                         thresholds.get('m_G') if mode in ('primary','extension') else None))
        if mode == 'primary' and rule == 'primary':
            opts.extend((f'{w}_minus_narrow',a,f'native_{w}',NATIVE_ENDPOINTS,None)
                        for w in spec['grid_widths'] if f'native_{w}' not in (a,b))
        if mode == 'stage':
            opts.append(('early_add_minus_narrow',a,'early_add',('F',),None))
        if mode in ('stage','plan'):
            opts.append(('late_add_minus_sham','late_sham','late_add',('G',),thresholds.get('m_L')))
        for comp, left, right, endpoints, margin in opts:
            detail, out = paired(cs,ids,comp,left,right,key,rule,endpoints,margin)
            rows.extend(detail)
            summary.extend(out)
    if mode == 'stage':
        assert sum(v['gate_status']=='eligible' for v in audits) == next(
            r['pair_present_n'] for r in summary if r['comparison'] == 'late_add_minus_sham')
    return rows, summary


def curves(zs, name):
    # These are means over blocks observed at each checkpoint, plus descriptive seed quantiles.
    values = defaultdict(list)
    counts = Counter()
    for z in zs:
        for arm, path in z['arms'].items():
            counts[arm] += 1
            denoms = {'train_correct':path['train_n'],'held_correct':path['held_n'],
                      **{f'{s}_correct':n for s,n in path['strata_n'].items()}}
            for row in path['rows']:
                for metric, val in zip(METRICS[1:],row[1:]):
                    if val is None:
                        continue
                    if metric in denoms:
                        if not denoms[metric]:
                            continue
                        val /= denoms[metric]
                        metric = metric.replace('_correct','_accuracy')
                    values[arm,row[0],metric].append(val)
    results = []
    for (arm,t,metric), x in sorted(values.items()):
        q10, q50, q90 = np.quantile(x, [.1,.5,.9])
        results.append({'wave':name,'arm':arm,'update':t,'metric':metric,'observed_n':len(x),'arm_n':counts[arm],
                        'mean':float(np.mean(x)),'q10':float(q10),'median':float(q50),'q90':float(q90)})
    return results


def write_csv(path, rows):
    columns = list(dict.fromkeys(k for row in rows for k in row))
    if path.suffix == '.gz':
        import io
        with path.open('wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0) as gp, \
                io.TextIOWrapper(gp, encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f,fieldnames=columns,lineterminator='\n')
            writer.writeheader(); writer.writerows(rows)
    else:
        with path.open('w',encoding='utf-8',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=columns,lineterminator='\n')
            writer.writeheader(); writer.writerows(rows)


def decision(summary, audits):
    lookup = {(r['comparison'],r['endpoint']):r for r in summary if r['rule']=='primary'}
    def row(k):
        return lookup.get(k,{})
    def upper(k,v):
        x = row(k).get('ci_high')
        return x is not None and x < v
    def lower(k,v):
        x = row(k).get('ci_low')
        return x is not None and x > v
    def coverage(k,events):
        q = row(k)
        return bool(q and q['pair_present_n'] and q['pair_present_n'] == q['pair_full_n']
                    and q[events]/q['pair_present_n'] >= .9)
    def margin(k):
        m = row(k).get('margin')
        return m is not None and upper(k,m) and lower(k,-m)
    out = {}
    g = ('wide_minus_narrow','G')
    if g in lookup:
        f,d = ('wide_minus_narrow','F'), ('wide_minus_narrow','D')
        m = row(g).get('margin')
        out = {'earlier_fit':upper(f,-10),'gap_expansion':lower(d,10),
               'adequate_native_coverage':coverage(g,'joint_both_clocks_n'),
               'restricted_held_negligible':margin(g), 'restricted_held_material':m is not None and (upper(g,-m) or lower(g,m)),
               'fit_dominates':all(upper(('wide_minus_narrow',p),0) for p in ('F_plus_G','F_minus_G'))}
        out['early_only_pattern'] = all(out[k] for k in ('earlier_fit','gap_expansion','adequate_native_coverage','restricted_held_negligible'))
        # Symmetric interpretation of the same linear contrasts; no new fitted parameters.
        plus, minus = ('wide_minus_narrow','F_plus_G'), ('wide_minus_narrow','F_minus_G')
        out['held_delay_dominates_restricted'] = lower(plus,0) and lower(d,0)
        out['held_speedup_dominates_restricted'] = lower(minus,0) and upper(plus,0)
    late = ('late_add_minus_sham','G')
    if late in lookup:
        eligible = [a for a in audits if a['gate_status']=='eligible']
        active = sum(a['activity_05'] for a in eligible)
        m = row(late).get('margin')
        early = ('early_add_minus_narrow','F')
        out |= {'early_fit_positive_control':upper(early,-10), 'adequate_late_coverage':coverage(late,'joint_G_n'),
                'late_activity_n':active,'late_eligible_n':len(eligible),
                'late_activity_gate':bool(eligible and active/len(eligible) >= .8),
                'restricted_late_negligible':margin(late),
                'restricted_late_material':m is not None and (upper(late,-m) or lower(late,m)),
                'gate_counts':dict(Counter(a['gate_status'] for a in audits))}
        out['active_late_equivalence'] = all(out[k] for k in ('early_fit_positive_control','adequate_late_coverage','late_activity_gate','restricted_late_negligible'))
    return out


def gate_diagnostics(audits):
    def distribution(x):
        x = [v for v in x if v is not None]
        return {'n':len(x),'min':min(x),'median':float(np.median(x)),'max':max(x)} if x else {'n':0}
    eligible = [a for a in audits if a['gate_status'] == 'eligible']
    fields = ('gate_update','gate_held_accuracy','late_insertion_max_abs','sham_matched_checkpoints',
              'maximum_logit_ratio_through','inp_move_at_activity_followup')
    out = {k:distribution(a[k] for a in eligible) for k in fields}
    out['early_insertion_max_abs'] = distribution(a['early_insertion_max_abs'] for a in audits)
    for target in ('train','held'):
        name = f'{target}_loss_at_activity_followup'
        deltas = [a['abl_'+name]-a[name] for a in eligible if a[name] is not None]
        out[f'{target}_ablation_loss_increase'] = distribution(deltas) | {'positive_n':sum(d>0 for d in deltas)}
    return out


def moderation(pair_rows):
    """Matched secondary scope contrasts of contrasts, not pooled width effects."""
    idx = {(r['wave'],r['block']):r for r in pair_rows if r['rule']=='primary' and r['comparison']=='wide_minus_narrow'}
    out = []
    for scope, es in [('zero',('F','G','D')),('grouped',('F','G','D')),('shuffle',('F',))]:
        matched = [(r,idx['primary',b]) for (w,b),r in idx.items() if w == scope and ('primary',b) in idx]
        for e in es:
            if not matched:
                continue
            assert all(a['horizon'] == b['horizon'] for a,b in matched)
            complete = [a['delta_'+e]-b['delta_'+e] for a,b in matched
                        if a['full_followup_both'] and b['full_followup_both']]
            value, ci = boot_mean(complete)
            bound = mean_box([(a[e+'_lower_bound']-b[e+'_upper_bound'], a[e+'_upper_bound']-b[e+'_lower_bound'])
                              for a,b in matched])
            tl,tu = paired_t(complete)
            out.append({'scope':scope,'reference':'primary','endpoint':e,'units':'updates',
                        'orientation':'scope width contrast minus matched reference width contrast',
                        'horizon':matched[0][0]['horizon'],'matched_n':len(matched),'matched_full_n':len(complete),
                        'estimate':float(value) if len(complete) else None,'ci_low':float(ci[0]) if len(complete) else None,
                        'ci_high':float(ci[1]) if len(complete) else None,'ci_t_low':tl,'ci_t_high':tu,
                        'identified_low':bound[0],'identified_high':bound[1]})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--traces',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--waves',nargs='+',required=True)
    args = parser.parse_args()
    assert len(args.waves) == len(set(args.waves))
    args.out.mkdir(parents=True,exist_ok=True)
    case_rows, pair_rows, effects, curve_rows, audit_rows = [],[],[],[],[]
    thresholds = json.loads(args.manifest.read_text()).get('thresholds',{})
    summary = {'bootstrap':{'draws':BOOT_DRAWS,'seed':BOOT_SEED},'thresholds':thresholds,'waves':{}}
    for key in args.waves:
        spec,zs = gather(args.traces,args.manifest,key)
        _,_,mode = wave(args.manifest,key)
        for z in zs:
            verify(z)
        prefix_audit = ext_check(zs,args.traces,args.manifest) if mode == 'extension' else None
        cs, maps, audits = export_cases(zs,key)
        detail, es = contrasts(zs,key,maps,audits,thresholds)
        case_rows.extend(cs); pair_rows.extend(detail); effects.extend(es); audit_rows.extend(audits)
        curve_rows.extend(curves(zs,key))
        arms = defaultdict(list)
        for c in cs:
            if c['rule'] == 'primary':
                arms[c['arm']].append(c)
        summary['waves'][key] = {'mode':mode,'spec':spec,'allocated_block_n':len(zs),
                                 'arms':{k:arm_summary(a) for k,a in sorted(arms.items())},
                                 'contrasts_primary_rule':[r for r in es if r['rule'] == 'primary'],
                                 'decision':decision(es,audits),'n_saved_paths':len(arms) and sum(map(len,arms.values())),
                                 'measured_worker_cpu_seconds':sum(z['worker_cpu_seconds'] for z in zs),
                                 'measured_worker_wall_seconds_sum':sum(z['worker_wall_seconds'] for z in zs)}
        if mode == 'stage':
            summary['waves'][key]['manipulation_diagnostics'] = gate_diagnostics(audits)
        if prefix_audit is not None:
            summary['waves'][key]['prefix_audit'] = prefix_audit
    summary['secondary_scope_interactions'] = moderation(pair_rows)
    for file, rows in [('cases.csv',case_rows),('paired.csv',pair_rows),('contrasts.csv',effects),
                       ('curves.csv.gz',curve_rows),('stage_audit.csv',audit_rows)]:
        write_csv(args.out/file,rows)
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print('verified',len(case_rows),'case × rule rows;',len(pair_rows),'paired block × rule rows;',len(effects),'contrast rows')


if __name__ == '__main__':
    main()
