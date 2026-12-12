"""Additional scope checks using the certified primary and perturbation cases."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from .metrics import iter_cases, load as load_json
from .run import MAIN_CAPS, dump, summarize
from .sensitivity import UNIT_CAPS, changed
from .solvers import RULES
from .sources import OPEN_BASES, OPEN_ELIGIBLE, load


def budgets(row, m):
    out = []
    for r in RULES:
        a = row['rules'][r]
        if a['status'] == 'impossible':
            out.append(m+1)
        elif a['status'] == 'unresolved':
            out.append(-1)
        else:
            assert a['status'] == 'optimal' and 0 <= a['k'] <= m
            out.append(a['k'])
    return out


def native_mean_challengers(primary, board):
    # This cohort can include entrants excluded from the primary matched cohort
    # for being baseline rank 1 (possibly tied) under a different rule.
    rank = np.asarray(board['ranks']['mean']['competition_ranks'])
    cohort = np.flatnonzero((rank >= 2) & (rank <= 20)).tolist()
    m = board['tasks']
    matched = set(board['matched'])
    excluded = sorted(set(cohort) - matched)
    leaders = {r: sorted(set(cohort) & set(board['ranks'][r]['leaders'])) for r in RULES}
    assert set(excluded) == set().union(*map(set, leaders.values()))
    idx = {p: i for i, p in enumerate(cohort)}
    caps = (0, *MAIN_CAPS)
    vals = {c: np.full((len(cohort), len(RULES)), -2, dtype=np.int64) for c in caps}
    for row in iter_cases(primary):
        p, c = row['target'], row['cap']
        if p in idx and c in vals:
            assert np.all(vals[c][idx[p]] == -2)
            vals[c][idx[p]] = budgets(row, m)
    assert all(np.all(v >= -1) for v in vals.values())
    return {'source_indices': cohort, 'matched_overlap_indices': sorted(set(cohort) & matched),
            'primary_matched_not_native_challenger_indices': sorted(matched - set(cohort)),
            'excluded_from_matched_as_other_rule_leaders': excluded,
            'source_indices_rank1_by_rule': leaders,
            'strict_first': {c: summarize(vals[c], m) for c in caps}}


def baseline_events(designs):
    kinds = {'all_raw': {}, 'task_omission': {}, 'roster_pruning': {}}
    for name, d in designs.items():
        if name == 'all_raw':
            key = name
        elif name.startswith('omit_task_'):
            key = 'task_omission'
        elif name.startswith('roster_'):
            key = 'roster_pruning'
        else:
            continue
        target = {d['roster_indices'][i] for i in d['target_indices']}
        winners = {'sole_first': {}, 'tied_first': {}}
        for r, p in d['source_indices_of_leaders'].items():
            mapped = sorted(target.intersection(p))
            winners['sole_first'][r] = mapped if len(p) == 1 else []
            winners['tied_first'][r] = mapped if len(p) > 1 else []
            assert all(s['rules'][r]['zero'] == len(winners['sole_first'][r]) for s in d['group'].values())
        kinds[key][name] = winners
    ans = {}
    for k, rows in kinds.items():
        if not rows:
            continue
        totals = {}
        for flag in ('sole_first', 'tied_first'):
            unique = set().union(*(set(ids) for rr in rows.values() for ids in rr[flag].values()))
            n = sum(len(ids) for rr in rows.values() for ids in rr[flag].values())
            totals[flag] = {'unique_target_source_indices': sorted(unique), 'target_rule_design_occurrences': n}
        ans[k] = {'n_designs': len(rows), 'totals': totals, 'events': rows}
    return ans


def floors(src, path, board):
    matched = np.asarray(board['matched'], dtype=np.int64)
    eligible = list(OPEN_ELIGIBLE)
    raw = src.raw[matched][:, eligible]
    below_j = raw < OPEN_BASES
    exact_j = raw == OPEN_BASES
    below = np.any(below_j, axis=1)
    base = {'matched_targets': len(matched),
            'floor_by_eligible_task': dict(zip((src.tasks[j] for j in eligible), OPEN_BASES.tolist(), strict=True)),
            'n_below_any': int(below.sum()), 'n_all_at_or_above': int((~below).sum()),
            'n_below_by_eligible_task': dict(zip((src.tasks[j] for j in eligible), below_j.sum(axis=0).tolist(), strict=True)),
            'n_exactly_at_floor_by_eligible_task': dict(zip((src.tasks[j] for j in eligible), exact_j.sum(axis=0).tolist(), strict=True)),
            'below_floor_tasks_by_target_source_index': {
                int(p): [src.tasks[eligible[j]] for j in np.flatnonzero(row)]
                for p, row in zip(matched, below_j, strict=True)
            }}
    m = board['tasks']
    v = {arm: {cap: np.full((len(matched), len(RULES)), -2, dtype=np.int64) for cap in UNIT_CAPS}
         for arm in ('four_task_display_response', 'four_task_raw_response')}
    indices = {p: i for i, p in enumerate(matched)}
    for row in iter_cases(path):
        if row['scenario'] in v:
            i, cap = indices[row['target']], row['cap']
            a = v[row['scenario']][cap]
            assert np.all(a[i] == -2)
            a[i] = budgets(row, m)
    base['paired'] = {}
    for cap in UNIT_CAPS:
        da, ra = (v[arm][cap] for arm in v)
        assert np.all(da >= -1) and np.all(ra >= -1)
        # Above the headroom floors, the four clipped affine endpoint maps
        # are monotone with slope at least 1 below ceiling. With the same
        # displayed score rows, ordinal and cardinal optima cannot worsen.
        known = (~below)[:, None] & (da >= 0) & (ra >= 0)
        assert np.all(ra[known] <= da[known])
        base['paired'][cap] = {}
        for label, mask in [('below_any_floor', below), ('all_at_or_above', ~below)]:
            base['paired'][cap][label] = {
                'n_targets': int(mask.sum()), 'raw_vs_display_changes': changed(da[mask], ra[mask], m),
                'raw_cap_arm': summarize(ra[mask], m), 'display_cap_arm': summarize(da[mask], m),
            }
    return base


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache', default=Path('cache'), type=Path)
    ap.add_argument('--root', default=Path('results'), type=Path)
    args = ap.parse_args()
    t = perf_counter()
    result = {}
    for src in load(args.cache):
        b = src.name
        pri = args.root/f'{b}-primary'/b
        sen = args.root/f'{b}-sensitivity'/b
        board = load_json(Path(f'{pri}-board.json'))
        designs = load_json(Path(f'{sen}-sensitivity-summary.json'))['designs']
        result[b] = {'native_mean_challengers': native_mean_challengers(Path(f'{pri}-primary-cases.jsonl.gz'), board),
                     'perturbed_baseline_events': baseline_events(designs)}
        if src.raw is not None:
            result[b]['controlled_response_chance_floors'] = floors(src, Path(f'{sen}-sensitivity-cases.jsonl.gz'), board)
    dump(args.root/'scope-checks.json', result)
    print(f'Scope checks wall seconds: {perf_counter()-t:.3f}')


if __name__ == '__main__':
    main()
