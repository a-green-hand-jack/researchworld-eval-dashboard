"""Check scientific adjudication inputs from the pinned compact handoff, not raw replay."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

ARMS = ('N', 'M', 'W', 'B0', 'BF')
KEYS = ('native_L', 'native_F', 'native_G', 'native_order', 'fork_G')
H = 12000


def matches(a, b):
    assert math.isclose(a, b, rel_tol=0., abs_tol=2e-10), (a, b)


def check_summary(xs, stats, support, tail):
    assert stats['n'] == stats['n_known'] == len(xs)
    matches(mean(xs), stats['mean'])
    assert stats['one_sided_alpha'] == tail
    for sign, limit in zip((1, -1), stats['e_ci'], strict=True):
        m = sign * limit / support
        assert -1 < m < 1
        logs = [math.log(w) + math.fsum(math.log1p(f * (sign*x/support-m)/(1+m)) for x in xs)
                for f, w in zip((.125, .25, .50, .75, .95), (.05, .10, .20, .25, .40))]
        largest = max(logs)
        matches(largest + math.log(math.fsum(math.exp(q-largest) for q in logs)), -math.log(tail))


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def check(root):
    path = root / 'summary.json'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == '9a6dbab1bb039f943d52d7d3f651cad4eca560a8549ccfb3570effcacfa0f47f'
    s = json.loads(path.read_bytes())
    panels = {}
    events = {}
    for name, n, prime, ntrain in [('primary', 512, 31, 528), ('coverage', 256, 31, 624),
                                    ('bridge', 80, 31, 576), ('prime47', 80, 47, 1214)]:
        panel = s['panels'][name]
        assert panel['missing_block_ids'] == panel['invalid_fork_blocks'] == panel['irrecoverable_producer_failures'] == []
        assert panel['numerical_failure_blocks'] == 0
        raw = rows(root / f'{name}_blocks.csv')
        assert [int(row['block']) for row in raw] == list(range(2001, 2001+n))
        effects, arm_events = {}, {a: [] for a in ARMS}
        for row in raw:
            assert [int(row[k]) for k in ('horizon', 'cadence', 'prime', 'n_train', 'n_holdout')] == [H, 25, prime, ntrain, prime**2-ntrain]
            clocks = {}
            for a in ARMS:
                assert row[a+'_fail'] == 'False' and int(row[a+'_last_scored']) == H
                f = int(row[a+'_F'])
                g = int(row[a+'_G']) if row[a+'_G'] else None
                arm_events[a].append((g is not None, g is not None and g-f >= 600))
                clocks[a] = f, g if g is not None else H
                assert int(row[a+'_Fcap']) == f and int(row[a+'_Gcap']) == clocks[a][1]
            nf, ng = clocks['N']; wf, wg = clocks['W']; bf, bg = clocks['BF']
            vals = [max(0, wg-wf)-max(0, ng-nf), wf-nf, wg-ng, max(0,wf-wg)-max(0,nf-ng), bg-ng]
            effects[int(row['block'])] = {k: t/H for k, t in zip(KEYS, vals, strict=True)}
            assert vals[0] + vals[1] == vals[2] + vals[3]
            if name == 'primary':
                assert bf == nf and bg-ng < -600 and ng > nf
                assert row['A'] == row['V'] == row['fork_valid'] == 'True'
                assert all(float(row[k]) == 0 for k in ('fork_logit_gap', 'first_old_grad_gap', 'first_old_update_state_gap'))
                assert float(row['fork_retention']) == 1
                matches(float(row['VC_plus']), (H-ng)/H)
                matches(float(row['VC_minus']), (ng-nf-25)/H)
        for k in KEYS:
            check_summary([v[k] for v in effects.values()], panel['effects'][k], 1., .005)
        for a in ARMS:
            assert sum(g for g, _ in arm_events[a]) == panel['event_detections'][a]['G']
            if a == 'N':
                continue
            for j, k in enumerate(('generalize', 'delayed')):
                d = [int(x[j])-int(y[j]) for x,y in zip(arm_events[a],arm_events['N'], strict=True)]
                disp = panel['paired_by_H_incidence_secondary'][a+'_minus_N'][k]
                assert (disp['arm_only'], disp['N_only'], disp['unknown']) == (d.count(1), d.count(-1), 0)
                check_summary(d, disp, 1., .025)
        for sign in ('plus', 'minus'):
            matches(mean(float(r['VC_'+sign]) for r in raw), panel['opportunity']['mean_VC_'+sign+'_lower_missing_as_zero'])
        events[name] = {a: tuple(sum(v) for v in zip(*arm_events[a])) for a in ARMS}
        panels[name] = effects
    for name, result in [('coverage', s['coverage_minus_primary']), ('bridge', s['extra_coverage_comparisons']['bridge-minus-primary']['differences'])]:
        for k in KEYS:
            pairs = [v[k] - panels['primary'][b][k] for b,v in panels[name].items()]
            check_summary(pairs, result[k], 2., .025)
    p = s['panels']['primary']; e = p['effects']
    for j, choose in enumerate((max, min)):
        r_from_lag = e['native_L']['e_ci'][j] + e['native_F']['e_ci'][j]
        r_from_gen = e['native_G']['e_ci'][j] + e['native_order']['e_ci'][j]
        matches(p['native_R']['e_ci'][j], choose(r_from_lag, r_from_gen))
    assert e['native_F']['e_ci'][0] > -.05 and e['native_F']['e_ci'][1] < .05
    assert all(e[k]['e_ci'][1] < -.05 for k in ('native_L','native_G','fork_G')) and p['native_R']['e_ci'][1] < -.05
    assert p['opportunity']['directional_gate_plus'] and p['opportunity']['directional_gate_minus']
    subset = [r for r in rows(root/'readout_pairs.csv') if (r['panel'],r['arm'],r['scope'],r['newborn_age']) == ('primary','BF','holdout','600')]
    assert [int(r['block']) for r in subset] == list(range(2001, 2513))
    primary_rows = rows(root/'primary_blocks.csv')
    after_first_g = sum(int(d['update']) > int(r['BF_G']) for d,r in zip(subset, primary_rows, strict=True))
    secondary = json.loads((root/'secondary.json').read_text())
    diag = next(r for r in secondary['readout'] if (r['panel'],r['arm'],r['scope'],r['newborn_age']) == ('primary','BF','holdout',600))
    for k, a, b in [('full_vs_old_acc','full','old'),('old_vs_N_acc','old','N'),('full_vs_N_acc','full','N')]:
        matches(mean((int(r[a+'_correct'])-int(r[b+'_correct']))/int(r['denominator']) for r in subset),diag[k]['mean'])
    print('Passed: all 928 assignments, caps and event states, five timing and eight paired occurrence intervals per panel, 10 matched interaction intervals, primary remainder and opportunity, age-600 masking means.')
    print('By-H (generalization, delayed) counts:', events)
    print(f'Primary BF age-600 readout after first G: {after_first_g}/{len(subset)}.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('results', type=Path)
    check(p.parse_args().results)
