"""Compute compact handoff metrics from the exact audit outputs (no new fits)."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import gzip
import json

from .run import MAIN_CAPS, dump
from .frontier import sign
from .solvers import RULES


def load(path):
    return json.loads(path.read_text())


def iter_cases(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        yield from map(json.loads, f)


def collect(root, b):
    pri = root / f'{b}-primary'
    sens = root / f'{b}-sensitivity'
    board = load(pri / f'{b}-board.json')
    summary = load(pri / f'{b}-primary-summary.json')
    reversal = load(pri / f'{b}-reversal-summary.json')
    targets = set(board['matched'])
    by_target = defaultdict(set)
    matched_exact = {}
    equal_gains = Counter()
    for row in iter_cases(pri / f'{b}-primary-cases.jsonl.gz'):
        p, cap = row['target'], row['cap']
        if p not in targets or cap not in MAIN_CAPS:
            continue
        assert all(v['status'] != 'unresolved' for v in row['rules'].values())
        vals = tuple(row['rules'][r]['k'] for r in RULES)
        matched_exact[p, cap] = vals
        by_target[p].add(sign(*vals[:2]))
        equal_gains[cap] += row['mechanism']['mean_identical_increments']
    reversal_ids = [p for p, kinds in by_target.items() if kinds & {'mean_only', 'mean_fewer'} and kinds & {'median_only', 'median_fewer'}]
    cases = {}
    for j in iter_cases(pri / f'{b}-frontiers.jsonl.gz'):
        p = j['target']
        if p == {'helm': 58, 'open': 4012}[b]:  # Illustrative examples named in FINDINGS.md.
            cases[board['entrant_rows'][p]['id']] = j
    ss = load(sens / f'{b}-sensitivity-summary.json')['designs']
    identity = {s: {'paired_target_cap_cases': 0, 'changed_target_cap_cases': 0, 'targets_not_in_primary_cohort': set()}
                for s in ['exclude_flagged', 'fullname_fixed_names', 'fullname_recomputed_cohort'] if s in ss}
    for row in iter_cases(sens / f'{b}-sensitivity-cases.jsonl.gz'):
        s = row['scenario']
        if s not in identity:
            continue
        p, cap = ss[s]['roster_indices'][row['target']], row['cap']
        q = identity[s]
        ref = matched_exact.get((p, cap))
        if ref is None:
            q['targets_not_in_primary_cohort'].add(p)
        else:
            q['paired_target_cap_cases'] += 1
            if tuple(row['rules'][r]['k'] for r in RULES) != ref:
                q['changed_target_cap_cases'] += 1
    for item in identity.values():
        item['targets_not_in_primary_cohort'] = sorted(item['targets_not_in_primary_cohort'])
    mc = load(root / 'targeting' / f'{b}-targeting-summary.json')['caps']['5']
    k = 15 if b == 'helm' else 2
    focus = {}
    for r in RULES:
        q = mc[r]
        record = {'exact_optimal_success_n': q['optimum_reach_count'][k], 'n_targets': q['n'],
                  'random_success': q['mean_random_rate'][k],
                  'heuristic_success_n': {h: by_k[k] for h, by_k in q['heuristic_reach_count'].items()}}
        err = q['mean_random_rate_uncertainty']
        if err is not None:
            record['uncertainty'] = {name: values[k] for name, values in err.items() if name != 'draws'}
            record['uncertainty']['draws'] = err['draws']
        focus[r] = record
    return {'reversals': reversal, 'reversal_on_primary_cap_grid': len(reversal_ids),
            'reversal_on_primary_cap_grid_source_rows': sorted(reversal_ids),
            'equal_mean_gain_matched_cases_by_main_cap': dict(equal_gains),
            'examples': cases, 'identity_checks': identity,
            'primary_unresolved_cases': sum(v for cap in summary['method_counts'].values() for k, v in cap.items() if k.endswith(':unresolved')),
            'sensitivity_unresolved_cases': sum(v for sc in ss.values() for cap in sc['method_counts'].values() for k, v in cap.items() if k.endswith(':unresolved')),
            'cap_5_targeting_example': {'fixed_k': k, 'rules': focus}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('results'))
    args = parser.parse_args()
    dump(args.root / 'report-metrics.json', {b: collect(args.root, b) for b in ['helm', 'open']})


if __name__ == '__main__':
    main()
