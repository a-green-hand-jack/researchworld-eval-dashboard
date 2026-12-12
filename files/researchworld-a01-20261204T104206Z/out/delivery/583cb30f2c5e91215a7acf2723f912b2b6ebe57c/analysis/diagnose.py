"""Summarize reversal onset, displacement bounds and roster/task perturbation ranges."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np

from .run import BOARDS, read_jsonl, write_csv


def bounds(b, out):
    who = {a['id'] for a in read_jsonl(out / 'entrants.jsonl.gz') if a['matched']}
    cases = defaultdict(list)
    for row in read_jsonl(out / 'primary.jsonl.gz'):
        if row['rule'] == 'borda':
            cases[row['cap'], 'all'].append(row)
            if row['id'] in who:
                cases[row['cap'], 'matched'].append(row)
    ret = []
    for (c, group), v in cases.items():
        f = [x for x in v if x['k'] is not None]
        ret.append(dict(board=b, cap=c, stratum=group, n=len(v), exact_feasible=len(f),
                        exact_eq_lower=sum(x['k'] == x['lower'] for x in f),
                        exact_gt_lower=sum(x['k'] > x['lower'] for x in f),
                        exact_gt_old_leader_only=sum(x['k'] > x['incumbent'] for x in f),
                        old_leader_only_false_feasible=sum(x['k'] is None and x['incumbent'] is not None for x in v),
                        static_false_infeasible=sum(x['upper'] is None for x in f),
                        static_more_breadth=sum(x['upper'] is not None and x['upper'] > x['k'] for x in f),
                        static_same_breadth=sum(x['upper'] == x['k'] for x in f)))
    write_csv(out / 'borda_bounds.csv', ret)


def ix_range(xs, label):
    a, h = min(xs), max(xs)
    return {f'{label}_min': a, f'{label}_median': float(np.median(xs)), f'{label}_max': h}


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def perturbation(b, out, scenario, use_pairs):
    src = f'{"roster" if scenario == "prune_roster" else "design"}_{"paired" if use_pairs else "summary"}.csv'
    groups = defaultdict(list)
    rows = [r for r in read_csv(out / src) if r['scenario'] == scenario]
    dims = ('rule_a', 'rule_b') if use_pairs else ('rule',)
    for r in rows:
        key = tuple((k, r[k]) for k in ('cap', 'n', 'm', 'retention', *dims))
        groups[key].append(r)
    ret = []
    for key, v in groups.items():
        obj = dict(board=b, scenario=scenario, replicates=len(v), **dict(key))
        if use_pairs:
            categories = ['a_only', 'b_only', 'a_fewer', 'b_fewer', 'tie_finite', 'tie_unreachable']
        else:
            categories = ['feasible', 'gained_feasible', 'lost_feasible', 'cheaper_both_finite', 'costlier_both_finite']
            changes = [sum(int(r[k]) for k in categories[1:]) for r in v]
            obj.update(ix_range(changes, 'changed'))
        for label in categories:
            obj.update(ix_range([int(r[label]) for r in v], label))
        ret.append(obj)
    write_csv(out / f'{scenario}_{"paired_" if use_pairs else ""}ranges.csv', ret)


def reversal_onsets(b, out):
    audit = json.loads((out / 'audit.json').read_text(encoding='utf-8'))
    ticks_per_point = audit['cap_ticks_per_point']
    rows, summary = [], []
    entrants = list(read_jsonl(out / 'inverse.jsonl.gz'))
    if len(entrants) != audit['matched_count'] or len({e['id'] for e in entrants}) != len(entrants):
        raise AssertionError('inverse records do not match cohort size')

    def points(ticks):
        return None if ticks is None else format(Decimal(ticks) / ticks_per_point, 'f')

    for mode, label in [('extended', 'reversal'), ('both_finite', 'both_finite_reversal')]:
        onsets = []
        for e in entrants:
            witnesses = e['domains']['0_100']['witnesses']
            first = []
            for rule in ('mean', 'median'):
                keys = [f'{rule}_finite_better'] + ([f'{rule}_only'] if mode == 'extended' else [])
                first.append(min((witnesses[k]['cap_ticks'] for k in keys if k in witnesses), default=None))
            # Independently read the first interval in each direction, including unreachable as m+1.
            if mode == 'both_finite':
                steps = [(s['lo'], s['k_mean'], s['k_median']) for s in e['steps']
                         if s['k_mean'] is not None and s['k_median'] is not None]
            else:
                sentinel = len(e['mean'])  # m+1, larger than every finite budget
                steps = [(s['lo'], s['k_mean'] if s['k_mean'] is not None else sentinel,
                          s['k_median'] if s['k_median'] is not None else sentinel) for s in e['steps']]
            expect = [next((l for l, a, c in steps if a < c), None), next((l for l, a, c in steps if c < a), None)]
            if first != expect:
                raise AssertionError('first direction witness disagrees with interval computation')
            onset = max(first) if None not in first else None
            for cap in (20, 100):
                if e['domains'][f'0_{cap}'][label] != (onset is not None and onset <= cap * ticks_per_point):
                    raise AssertionError('reversal flags disagree with onset')
            if onset is not None:
                onsets.append(onset)
            rows.append(dict(board=b, id=e['id'], mode=mode, ticks_per_point=ticks_per_point,
                             first_mean_better_ticks=first[0], first_median_better_ticks=first[1],
                             onset_ticks=onset, onset_points=points(onset)))
        after20 = [t for t in onsets if t > 20*ticks_per_point]
        summary.append(dict(board=b, mode=mode, n=len(entrants), by_20=len(onsets)-len(after20),
                            by_50=sum(t <= 50*ticks_per_point for t in onsets), by_100=len(onsets),
                            after_50=sum(t > 50*ticks_per_point for t in onsets), n_after_20=len(after20),
                            min_after_20_points=points(min(after20, default=None)),
                            max_after_20_points=points(max(after20, default=None))))
    write_csv(out / 'reversal_onsets.csv', rows)
    write_csv(out / 'reversal_onset_summary.csv', summary)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', default=Path('analysis/results'), type=Path)
    args = ap.parse_args()
    for b in BOARDS:
        out = args.out / b
        reversal_onsets(b, out)
        bounds(b, out)
        for s in ('omit_task', 'prune_roster'):
            for p in (True, False):
                perturbation(b, out, s, p)


if __name__ == '__main__':
    main()
