#!/usr/bin/env python3
"""Independently summarize primary authored results from exported ledgers.

Run against the paper analysis/results directory. No trainer or analyzer imports.
The independent matched-scope interval verifier is scripts/check_matched_scope.py.
"""
import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median, stdev
from math import sqrt, isclose
from collections import Counter
from scipy.stats import t


def load(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def paired_t(values):
    n = len(values)
    avg = fmean(values)
    half = t.ppf(.975, n-1) * stdev(values) / sqrt(n)
    return {"n": n, "mean": avg, "pointwise_t95": [avg-half, avg+half]}


def compare(a, b):
    assert a['n'] == b['n']
    for x, y in zip([a['mean'], *a['pointwise_t95']], [b['mean'], *b['pointwise_t95']], strict=True):
        assert isclose(x, y, rel_tol=1e-12, abs_tol=1e-12), (a, b)


def check(root):
    blocks = load(root/'primary_blocks.csv')
    by_id = {int(r['block']): r for r in blocks}
    assert len(blocks) == 512 and set(by_id) == set(range(2001, 2513))
    raw = json.loads((root/'summary.json').read_text())['panels']['primary']
    diagnostics = json.loads((root/'secondary.json').read_text())
    by_h = {a: Counter() for a in ('W','BF')}
    states = {a: Counter() for a in ('N','M','W','B0','BF')}
    measure = {a: [] for a in states}
    before = Counter(before=0, at=0, after=0)
    activity = [[], []]
    kept = assessed = 0
    for r in blocks:
        assert int(r['horizon']) == 12000 and int(r['cadence']) == 25
        assert r['fork_attach'] == r['fork_valid'] == r['V'] == r['A'] == 'True'
        nfit, bf_g = int(r['N_F']), int(r['BF_G'])
        assert nfit == int(r['BF_F']) and float(r['first_old_update_state_gap']) == 0
        assert int(r['activation_update']) == nfit + 600
        before['before' if bf_g < nfit+600 else 'after' if bf_g > nfit+600 else 'at'] += 1
        ng = int(r['N_Gcap'])
        assert ng-bf_g > 600
        plus, minus = (12000-ng)/12000, max(0, ng-nfit-25)/12000
        for target, v, name in zip(activity, (plus, minus), ('VC_plus','VC_minus'), strict=True):
            assert isclose(v, float(r[name]), abs_tol=1e-12)
            target.append(v)
        a, k = int(r['fork_n_assessed']), int(r['fork_n_train_retained'])
        assert a == k == (12000 - nfit)//25 and a > 0
        kept += k
        assessed += a
        obs = {}
        for arm in states:
            f = int(r[arm+'_F'])
            event = int(r[arm+'_G']) if r[arm+'_G'] else None
            cap = int(r[arm+'_Gcap'])
            assert (event if event is not None else 12000) == cap
            detected = event is not None
            delayed = detected and event-f >= 600
            if detected:
                assert event >= f
            obs[arm] = (detected, delayed)
            states[arm].update(detected=int(detected), delayed=int(delayed), censor=int(not detected), observed_at_H=int(event==12000))
            if r[arm+'_G10'] and r[arm+'_G90']:
                duration = int(r[arm+'_G90'])-int(r[arm+'_G10'])
                assert duration >= 0
                measure[arm].append(duration)
        for arm in by_h:
            for name, a, n in zip(('generalize','delayed'), obs[arm], obs['N'], strict=True):
                by_h[arm][name,int(a)-int(n)] += 1
    discordance = {}
    for arm, outcomes in by_h.items():
        discordance[arm] = {}
        for name in ('generalize','delayed'):
            wins, losses = outcomes[name,1], outcomes[name,-1]
            net = (wins-losses)/512
            got = raw['paired_by_H_incidence_secondary'][arm+'_minus_N'][name]
            assert (wins, losses, 512) == (got['arm_only'], got['N_only'], got['n'])
            assert isclose(net, got['mean'], abs_tol=1e-12)
            discordance[arm][name] = {'arm_only': wins, 'N_only': losses, 'mean':net}
    clock = {a: {'both':len(v), 'median':median(v), 'min':min(v), 'max':max(v)} for a,v in measure.items()}
    keys = ('full_vs_old_acc','old_vs_N_acc','full_vs_N_acc')
    readout = {}
    with (root/'readout_pairs.csv').open(newline='') as f:
        for r in csv.DictReader(f):
            if (r['panel'],r['arm'],r['scope'],r['newborn_age']) != ('primary','BF','holdout','600'):
                continue
            b = int(r['block'])
            assert b not in readout and int(r['update']) == int(by_id[b]['N_F'])+600
            denominator = int(r['denominator'])
            assert denominator == 433
            n, old, full = [int(r[k]) for k in ('N_correct','old_correct','full_correct')]
            readout[b] = [(full-old)/denominator, (old-n)/denominator, (full-n)/denominator]
    assert readout.keys() == by_id.keys()
    reference = [r for r in diagnostics['readout'] if (r['panel'],r['arm'],r['scope'],r['newborn_age']) == ('primary','BF','holdout',600)]
    assert len(reference) == 1
    matched = dict(zip(keys, (paired_t(v) for v in zip(*readout.values(), strict=True)), strict=True))
    for key, value in matched.items():
        compare(value, reference[0][key])
    shorts = [r for r in load(root/'short_caps.csv') if r['panel']=='primary']
    for h in (6000, 9000):
        sub = [r for r in shorts if int(r['short_horizon'])==h]
        assert len(sub) == len(by_id) and {int(r['block']) for r in sub} == by_id.keys()
        assert {int(r['scale_horizon']) for r in sub} == {12000}
        s, = [r for r in diagnostics['short_caps'] if (r['panel'],r['short_horizon'])==('primary',h)]
        for k in ('native_L','fork_G'):
            q = paired_t([float(r[k]) for r in sub])
            assert q['pointwise_t95'][1] < 0
            compare(q,s[k])
    return dict(status='PASS', n=len(blocks), bf_G_vs_age600=before, fit_checks=dict(retained=kept, assessed=assessed),
                all_assigned_verified_headroom=dict(plus=fmean(activity[0]),minus=fmean(activity[1])),
                arm_events=states, paired_incidence=discordance, conditional_transition=clock,
                holdout_age600_paired_t=matched, matched_short_caps=[6000,9000])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('results', type=Path)
    print(json.dumps(check(ap.parse_args().results), indent=2, sort_keys=True))
