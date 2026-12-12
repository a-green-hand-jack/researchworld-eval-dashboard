"""Recompute calibration choice and freeze counts/margins from completed pilot traces."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import stats

from endpoints import one_case
from inference import LINEAR
from run import read, wave
from verify_replay import compare


def gather(root, manifest, name):
    spec, blocks, mode = wave(manifest, name)
    byteset = sorted((root/name).glob('*.json.gz'))
    if {int(f.name.split('.')[0]) for f in byteset} != set(blocks) or len(byteset) != len(blocks):
        raise ValueError(f'{root/name}: incomplete or unexpected block ledger')
    result = [read(root/name/f'{b}.json.gz') for b in blocks]
    assert all((z['spec'], z['mode'], z['block']) == (spec, mode, b) for z,b in zip(result, blocks))
    return spec, result


def reference(root, manifest):
    doc = json.loads(manifest.read_text())
    opportunity, records = [], []
    for name in doc['reference_order']:
        try:
            spec, zs = gather(root, manifest, name)
        except ValueError:
            if opportunity:
                # Later ranked waves cannot alter the already-qualified first choice.
                break
            raise
        H = spec['H']
        arms = [z['arms']['native_128'] for z in zs]
        horizons = sorted({H, *[h for h in (1500, 3000, 6000, 12000) if h <= H]})
        checked = []
        for h in horizons:
            cs = [one_case(a, h) for a in arms]
            eligible = sum(c['event_F'] and (not c['event_G'] or c['T_F'] < c['T_G']) for c in cs)
            joint = sum(c['event_F'] and c['event_G'] for c in cs)
            delay = sum(c['completed'] == 1 for c in cs)
            failed = sum(not c['full_followup'] for c in cs)
            half_joint = sum(c['event_F'] and c['event_G'] and max(c['T_F'],c['T_G']) <= h/2 for c in cs)
            checked.append({'H': h, 'joint': joint, 'completed': delay, 'eligible': eligible, 'failures': failed,
                            'half_joint': half_joint, 'passes': joint >= 3 and delay >= 2 and eligible >= 3 and failed == 0})
        ok = checked[-1]['passes']
        best = next((q for q in checked if q['passes'] and q['half_joint'] >= 3), checked[-1])
        rec = {'name': name, 'spec': spec, 'checked': checked, 'chosen_cap_if_selected': best['H'],
               'worker_cpu_seconds': sum(z['worker_cpu_seconds'] for z in zs)}
        records.append(rec)
        if ok:
            opportunity.append(rec)
    select = (opportunity[0] if opportunity else
              next((r for r in records if r['checked'][-1]['joint'] >= 3), None) or
              max(records, key=lambda r: r['checked'][-1]['joint']))
    return {'candidates': records, 'selected_wave': select['name'], 'opportunity_requirement_met': bool(opportunity),
            'selected_spec': select['spec'] | {'H': select['chosen_cap_if_selected']}}


def target_n(sd, margin):
    if margin is None or not np.isfinite(sd):
        return None
    for n in range(16, 100001):
        if np.sqrt(n)*margin/sd >= stats.t.ppf(.975, n-1)+stats.norm.ppf(.90):
            return n
    return None


def assess(root, manifest, name):
    spec, zs = gather(root, manifest, name)
    H, w0, w1 = (spec[k] for k in ('H','narrow','wide'))
    inds = {'narrow': (f'native_{w0}', False), 'wide': (f'native_{w1}', False),
            'sham': ('late_sham', True), 'add': ('late_add', True)}
    n = len(zs)
    eligible = sum(z['gate_status'] == 'eligible' for z in zs)
    qlo = float(stats.beta.ppf(.10, eligible, n-eligible+1)) if eligible else 0.
    unfolded = [{k: one_case(z['arms'][a], H, post_gate=pg) for k,(a,pg) in inds.items() if a in z['arms']} for z in zs]
    narrow_times = [d['narrow']['T_G'] for d in unfolded if d['narrow']['event_G']]
    sham_times = [d['sham']['T_G'] for d in unfolded if 'sham' in d and d['sham']['event_G']]
    native_ok = len(narrow_times) >= .75*n
    late_ok = eligible >= 4 and len(sham_times) >= .75*eligible
    median_narrow = float(np.median(narrow_times)) if native_ok else None
    median_sham = float(np.median(sham_times)) if late_ok else None
    mG = .25*median_narrow if native_ok else None
    mL = .25*median_sham if late_ok else None

    def dispersion(left, right, measure):
        ff, gg = LINEAR[measure]
        d = [ff*(z[right]['F']-z[left]['F'])+gg*(z[right]['G']-z[left]['G'])
             for z in unfolded if right in z and z[left]['full_followup'] and z[right]['full_followup']]
        return {'pair_n': len(d), 'sd': float(np.std(d, ddof=1)) if len(d) > 1 else None}

    native = {k: dispersion('narrow','wide',k) for k in LINEAR}
    late = dispersion('sham','add','G')
    for vals, margin in ((native['G'],mG),(late,mL)):
        s = max(10.,1.25*vals['sd']) if vals['sd'] is not None else float('nan')
        vals.update({'planning_sd': s if np.isfinite(s) else None, 'target_n': target_n(s,margin),
                     'target_n_double_sd': target_n(2*s,margin)})
    return {'wave': name, 'spec': spec, 'N': n, 'eligible': eligible, 'eligible_lower_p90': qlo,
            'narrow_G_event_n': len(narrow_times), 'sham_G_event_n': len(sham_times),
            'needs_reference_extension': not (native_ok and late_ok),
            'median_narrow_G': median_narrow, 'median_sham_G': median_sham, 'm_G': mG, 'm_L': mL,
            'native_dispersion': native, 'late_dispersion': late,
            'median_cpu_seconds_by_arm': {a: float(np.median([z['arms'][a]['cpu_seconds'] for z in zs if a in z['arms']]))
                                          for a in zs[0]['arms']},
            'cpu_seconds': sum(z['worker_cpu_seconds'] for z in zs)}


def confirmation(report, reference_report):
    spec = report['spec']
    wanted_primary = max(24, report['native_dispersion']['G']['target_n'] or 24)
    wanted_late_eligible = max(24, report['late_dispersion']['target_n'] or 24)
    lower_p = report['eligible_lower_p90']
    wanted_stage = next((i for i in range(wanted_late_eligible, 97)
                         if stats.binom.sf(wanted_late_eligible-1,i,lower_p) >= .9), None)
    n = min(96, wanted_primary)
    s = min(96, wanted_stage or 96)
    arm_secs = report['median_cpu_seconds_by_arm']
    narrow_sec = arm_secs[f'native_{spec["narrow"]}']
    wide_sec = arm_secs[f'native_{spec["wide"]}']
    both = narrow_sec + wide_sec
    # Conservative provisioning: 4 native widths ≤ twice main-pair cost; 3 scope waves + 2H rerun.
    def projected(n, s):
        return 1.5*(2*both*n+3*both*min(n,32)+both*min(n,24)+2*both*n+3*both*s)/3600
    while n > 16 and projected(n,s) > 30 and s <= 24:
        n -= 1
    while s > 24 and projected(n,s) > 30:
        s -= 1
    while n > 16 and projected(n,s) > 30:
        n -= 1
    while s > 16 and projected(n,s) > 30:
        s -= 1
    horizon = spec['H']
    primary = [30101,30101+n]
    scopes = [30101,30101+min(n,32)]
    return {'default_spec': spec, 'reference': reference_report, 'planning': report,
            'precision': {'wanted_primary': wanted_primary, 'wanted_late_eligible': wanted_late_eligible,
                          'wanted_stage_starts_within_96': wanted_stage,
                          'forecast_eligible_at_lower_yield': s*lower_p,
                          'forecast_worker_cpu_hours_including_2H_reserve': projected(n,s)},
            'thresholds': {'fit_pct':99,'held_pct':95,'cadence':10,'persistence':3,'late_L':horizon,
                           'shuffle_H':horizon,'m_G':report['m_G'],'m_L':report['m_L'],'extension_trigger_joint_below':.9,
                           'fit_support_upper_below':-10,'gap_support_lower_above':10,'activity_fraction':.8,'activity_ratio':.05},
            'waves': {'primary':{'mode':'primary','block_range':primary},
                      'stage':{'mode':'stage','block_range':[40101,40101+s]},
                      'shuffle':{'mode':'shuffle','block_range':scopes},
                      'grouped':{'mode':'grouped','block_range':scopes},
                      'zero':{'mode':'zero','block_range':scopes},
                      'prime23':{'mode':'altprime','block_range':[50101,50101+min(n,24)],
                                 'override':{'p':23,'train_n':(23**2*spec['train_n']+spec['p']**2//2)//spec['p']**2}},
                      'extension':{'mode':'extension','block_range':primary}}}


def performance_validation(root, manifest, original_wave):
    spec, zs = gather(root,manifest,'planning_ftz')
    assert spec['flush_denormal']
    result = []
    for z in zs:
        file = f'{z["block"]}.json.gz'
        original = root/original_wave/file
        replay = root/'planning_ftz'/file
        try:
            compare(original,replay,compare_ftz=True)
            exact = True
        except ValueError:
            exact = False
        result.append({'block': z['block'], 'exact_non_timing_payload': exact,
                       'original_worker_cpu_seconds': read(original)['worker_cpu_seconds'],
                       'ftz_worker_cpu_seconds': z['worker_cpu_seconds']})
    return {'all_equal':all(r['exact_non_timing_payload'] for r in result),'representative_planning_blocks':result}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--traces', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--planning', type=Path)
    p.add_argument('--planning-wave', default='planning')
    p.add_argument('--performance-validation',type=Path,help='Optional manifest for exact matched FTZ validation vs first planning wave.')
    a = p.parse_args()
    ref = reference(a.traces,a.reference)
    if a.planning is None:
        result = {'default_spec':ref['selected_spec'],'reference':ref,
                  'waves':{'planning':{'mode':'plan','block_range':[20101,20109]}}}
    else:
        rep = assess(a.traces,a.planning,a.planning_wave)
        prior = json.loads(a.planning.read_text())
        perf = performance_validation(a.traces,a.performance_validation,'planning') if a.performance_validation else prior.get('performance_validation')
        if rep['needs_reference_extension'] and a.planning_wave == 'planning':
            result = prior
            result['first_planning_assessment'] = rep
            override = {'H':min(24000,2*rep['spec']['H'])}
            if perf and perf['all_equal']:
                override['flush_denormal'] = True
            result['waves']['planning2'] = {'mode':'plan','block_range':[20101,20109],'override':override}
        else:
            result = confirmation(rep,ref)
            if perf and perf['all_equal']:
                result['default_spec'] = result['default_spec'] | {'flush_denormal':True}
        if perf:
            result['performance_validation'] = perf
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    main()
