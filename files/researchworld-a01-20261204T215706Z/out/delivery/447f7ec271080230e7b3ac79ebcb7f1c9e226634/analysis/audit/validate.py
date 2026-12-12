"""Seeded exact oracles and independent reranking of released primary cases."""
import argparse
from fractions import Fraction
from pathlib import Path
import gzip
import json
from time import perf_counter

import numpy as np
from scipy.stats import rankdata

from . import frontier
from .run import CAPS, additive, cohort, dump
from .solvers import Board, RULES, SCALE, lattice, subsets
from .sources import load

SEED = 294433


def oracle(b, p, u, cofirst, include_upper=False, base_twice=None):
    ss, masks = subsets(b.m)
    x = b.x[p]
    row = np.where(masks, u, x)
    # Direct recomputation from modified score columns for each task endpoint.
    if base_twice is None:
        base_twice = (rankdata(b.x, axis=0, method='average')*2).astype(np.int64)
    amended = b.x.copy()
    amended[p] = u
    amended_twice = (rankdata(amended, axis=0, method='average')*2).astype(np.int64)
    totals = base_twice.sum(axis=1) + masks @ (amended_twice-base_twice).T
    rival_totals = totals.copy()
    rival_totals[:, p] = 0
    ordered = np.sort(row, axis=1)
    peer = np.delete(b.x, p, axis=0)
    peer_ord = np.sort(peer, axis=1)
    a, c = (b.m-1)//2, b.m//2
    gaps = {'mean': row.sum(axis=1)-peer.sum(axis=1).max(),
            'median': ordered[:, a]+ordered[:, c]-np.max(peer_ord[:, a]+peer_ord[:, c]),
            'borda': totals[:, p] - rival_totals.max(axis=1)}
    if include_upper:
        gaps['upper_median'] = ordered[:, c] - peer_ord[:, c].max()
    ks = {}
    for r, gap in gaps.items():
        idx = np.flatnonzero(gap >= (0 if cofirst else 1))
        ks[r] = len(ss[idx[0]]) if len(idx) else None
    return ks


def tests():
    rng = np.random.default_rng(SEED)
    result = {'seed': SEED, 'random_case_comparisons': 0, 'random_board_count': 0,
              'random_inverse_comparisons': 0, 'random_cut_oracle_comparisons': 0}
    # Ties, one-task, even median enumeration and (>8) exact nested-threshold path.
    for m in [1, 2, 3, 5, 6, 8, 10, 12]:
        for _ in range(35):
            n = int(rng.integers(2, 12))
            b = Board(rng.integers(0, 21, size=(n, m), dtype=np.int64))
            p = int(rng.integers(n))
            u0 = np.minimum(20, b.x[p]+rng.integers(0, 21, size=m))
            borders = [b.x[p], u0, np.minimum(20, u0 + rng.integers(0, 10, size=m)), np.full(m, 20)]
            result['random_board_count'] += 1
            for tied in [False, True]:
                prev = [m+1]*4
                for u in borders:
                    c = b.case(p, u, tied)
                    exact = oracle(b, p, u, tied, include_upper=True)
                    actual = {r: c.solve(r).k for r in exact}
                    assert actual == exact, (m, b.x, p, u, tied, exact, actual)
                    budgets = [k if k is not None else m+1 for k in actual.values()]
                    assert np.all(np.array(budgets) <= prev)
                    prev = budgets
                    result['random_case_comparisons'] += len(actual)
            if m % 2 or m <= 8:
                preds = [frontier.mean_inverse(b.x[p], b.rival_score(p, 'mean'), 20),
                         frontier.median_inverse(b.x[p], b.rival_score(p, 'median'), 20)]
                test_caps = sorted({*map(Fraction, range(21)),
                                    *(v for a in preds for v in a if v is not None)})
                probes = test_caps + [(a+z)/2 for a, z in zip(test_caps[:-1], test_caps[1:], strict=True)]
                for d in probes:
                    y = Board(b.x * d.denominator)
                    u = np.minimum(20*d.denominator, y.x[p]+d.numerator)
                    predicted = [frontier.breadth(a, d, a[0] == 0) for a in preds]
                    c = y.case(p, u)
                    k = [c.solve(r).k for r in ('mean', 'median')]
                    assert k == predicted, (m, b.x, p, d, preds, k, predicted)
                    result['random_inverse_comparisons'] += 2
                    if d in test_caps:
                        exact = oracle(y, p, u, False)
                        assert [exact[r] for r in ('mean', 'median')] == predicted
                        result['random_cut_oracle_comparisons'] += 2
    # Explicit opponent displacement: one upgrade leaves the target tied on
    # unmodified rival Borda totals, but it is sole first after reranking.
    b = Board(np.array([[2], [3], [0]], dtype=np.int64))
    c = b.case(0, np.array([4]))
    a = c.solve('borda')
    assert a.k == 1 and a.static_upper is None and c.replay('borda', a.support, rerank=True)
    return result


def snapshot(src, path):
    rng = np.random.default_rng(SEED)
    b = Board(lattice(src.shown))
    matched = set(cohort(b))
    selected = set(rng.choice(sorted(set(range(b.n)) - matched), size=min(b.n-len(matched), 30), replace=False))
    relevant = matched | selected
    n_exhaust = 0
    n_direct = 0
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            p, d = row['target'], row['cap']
            assert d in CAPS
            if p not in relevant and src.name != 'helm':
                continue
            u = additive(b.x[p], d)
            c = b.case(p, u)
            if b.m == 6:
                exact = oracle(b, p, u, False)
                assert all(row['rules'][r]['status'] != 'unresolved' and row['rules'][r]['k'] == v for r, v in exact.items())
                n_exhaust += 1
            for r, record in row['rules'].items():
                feasible = record['status'] != 'impossible'
                assert c.replay(r, record.get('support', range(b.m)), rerank=True) == feasible
                n_direct += 1
    return {'board': src.name, 'sample_seed': SEED, 'exhaustive_reference_cases': n_exhaust,
            'direct_row_replays': n_direct, 'matched_directly_replayed_targets': len(matched),
            'matched_exhaustive_reference_targets': len(matched) if src.name == 'open' else 0,
            'sampled_nonmatched_target_indices': sorted(map(int, selected)) if src.name == 'open' else []}


def snapshot_full_open(src, path):
    b = Board(lattice(src.shown))
    assert src.name == 'open' and b.m == 6
    base_twice = (rankdata(b.x, axis=0, method='average')*2).astype(np.int64)
    seen = set()
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            p, cap = row['target'], row['cap']
            u = additive(b.x[p], cap)
            exact = oracle(b, p, u, False, base_twice=base_twice)
            for r in RULES:
                a = row['rules'][r]
                assert a['status'] == ('impossible' if exact[r] is None else 'optimal') and a['k'] == exact[r]
            assert (p, cap) not in seen
            seen.add((p, cap))
    assert len(seen) == b.n * len(CAPS)
    return {'board': src.name, 'target_cap_cases': len(seen), 'rule_cases': len(seen)*len(RULES),
            'subsets_per_case': 2**b.m, 'mismatches': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', default='cache', type=Path)
    parser.add_argument('--root', default='results', type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--synthetic-only', action='store_true')
    scope.add_argument('--open-all', action='store_true', help='exhaust every subset for every Open LLM primary case')
    args = parser.parse_args()
    start = perf_counter()
    if args.open_all:
        src = next(s for s in load(args.cache) if s.name == 'open')
        result = snapshot_full_open(src, args.root / 'open-primary' / 'open-primary-cases.jsonl.gz')
        dump(args.root / 'open-all-exhaustive.json', result)
        print(json.dumps(result, indent=2))
        print('full Open LLM validation wall seconds:', round(perf_counter()-start, 3))
        return
    result = {'synthetic': tests(), 'snapshots': []}
    if not args.synthetic_only:
        for src in load(args.cache):
            result['snapshots'].append(snapshot(src, args.root / f'{src.name}-primary' / f'{src.name}-primary-cases.jsonl.gz'))
        dump(args.root / 'validation.json', result)
    print(json.dumps(result, indent=2))
    print('validation wall seconds:', round(perf_counter()-start, 3))


if __name__ == '__main__':
    main()
