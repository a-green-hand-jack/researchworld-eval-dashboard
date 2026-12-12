"""Independent referee cross-check of release #11's cardinal results.

Usage: python reviews/check_release11.py PINNED_INPUT_DIR REPLAY_OUTPUT_DIR
Reads only the already hash-verified aggregate snapshots; imports no audit code.
This is a referee check, not part of the paper's reproduction software.
"""
import csv
import gzip
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import rankdata

Q = 10**12


def read_source(folder, board):
    if board == 'helm':
        data = json.loads((folder / 'helm_subjects.json').read_text())
        ids, scores = [], []
        for row in data['rows']:
            fields = dict(kv.split('=', 1) for kv in row[2]['run_spec_names'][0].split(':', 1)[1].split(','))
            ids.append(','.join(f'{k}={fields[k]}' for k in ('model', 'method', 'eval_split')))
            scores.append([cell['value'] for cell in row[2:]])
        return ids, np.array(scores)
    tasks = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')
    table = pq.read_table(folder / 'openllm.parquet', columns=['eval_name', *tasks])
    return table['eval_name'].to_pylist(), np.stack([table[t].to_numpy() for t in tasks], axis=1) / 100


def rows(path):
    with gzip.open(path, 'rt', newline='') as fh:
        yield from csv.DictReader(fh)


def check(inputs, results, board):
    ids, scores = read_source(inputs, board)
    x = np.rint(Q * scores).astype(np.int64)
    n, m = x.shape
    loc = {ident: i for i, ident in enumerate(ids)}
    lo, hi = (m - 1) // 2, m // 2
    totals = x.sum(axis=1)
    s = np.sort(x, axis=1)
    meds = s[:, lo] + s[:, hi]
    borda = rankdata(x, axis=0).sum(axis=1)
    ranks = np.array([rankdata(-v, method='min') for v in (totals, meds, borda)])
    cohort = {ids[i] for i in np.flatnonzero((ranks.min(axis=0) >= 2) & (ranks.min(axis=0) <= 20))}
    delivered = list(rows(results / 'entrants.csv.gz'))
    assert cohort == {r['entrant'] for r in delivered if r['matched'] == '1'}
    assert len(delivered) == n
    for r in delivered:
        assert r['entrant'] in loc
        assert tuple(int(r[k + '_rank']) for k in ('mean', 'median', 'borda')) == tuple(ranks[:, loc[r['entrant']]])
    others = {k: np.array([np.max(np.delete(v, j)) for j in range(n)])
              for k, v in [('mean', totals), ('median', meds)]}
    if m == 6:
        masks = np.array(list(itertools.product((False, True), repeat=m)))
        sizes = masks.sum(axis=1)

    def minimum(i, rule, cap):
        y = np.minimum(x[i] + cap, Q)
        rival = others[rule][i]
        if rule == 'mean':
            gains = sorted(y - x[i], reverse=True)
            winning = np.flatnonzero(np.r_[totals[i], totals[i] + np.cumsum(gains)] > rival)
            return int(winning[0]) if winning.size else m + 1
        if m == 6:
            vals = np.sort(np.where(masks, y, x[i]), axis=1)
            return int(np.min(sizes[vals[:, lo] + vals[:, hi] > rival], initial=m + 1))
        # To independently verify the odd-median minimum, score a concrete
        # support after upgrading all possible new crossings, one at a time.
        eligible = np.flatnonzero((2*x[i] <= rival) & (2*y > rival))
        v = x[i].copy()
        if 2*np.sort(v)[hi] > rival:
            return 0
        for k, j in enumerate(eligible, 1):
            v[j] = y[j]
            if 2*np.sort(v)[hi] > rival:
                return k
        return m + 1

    comparisons = 0
    five_point = {k: [] for k in ('mean', 'median', 'borda')}
    for row in rows(results / 'primary_cases.csv.gz'):
        ident, rule, cap = row['entrant'], row['rule'], int(row['cap'])
        k = int(row['k']) if row['k'] else m + 1
        if ident in cohort and cap == 5:
            five_point[rule].append(k)
        if rule in others:
            assert minimum(loc[ident], rule, cap*Q//100) == k, row
            comparisons += 1

    # Minimum-cap certificates and completeness across budgets imply all
    # between-onset states by monotonicity. Verify with the independent oracle.
    thresholds = {}
    for row in rows(results / 'inverse_frontiers.csv.gz'):
        e, r, k = row['entrant'], row['rule'], int(row['budget'])
        key = e, r, k
        assert key not in thresholds
        if not row['first_cap_int']:
            assert minimum(loc[e], r, Q) > k, row
            thresholds[key] = Q + 1
        else:
            d = int(row['first_cap_int'])
            assert minimum(loc[e], r, d) <= k, row
            assert not d or minimum(loc[e], r, d - 1) > k, row
            thresholds[key] = d
    assert set(thresholds) == set(itertools.product(cohort, others, range(m + 1)))
    reversals = {}
    for limit in (20, 100):
        c = limit*Q//100
        strict, finite = 0, 0
        for e in cohort:
            points = {0, c} | {d for (ident, _, _), d in thresholds.items() if ident == e and d <= c}
            pairs = [(minimum(loc[e], 'mean', d), minimum(loc[e], 'median', d)) for d in points]
            signs = {(a > b) - (a < b) for a, b in pairs}
            signs_finite = {(a > b) - (a < b) for a, b in pairs if max(a, b) <= m}
            strict += {-1, 1}.issubset(signs)
            finite += {-1, 1}.issubset(signs_finite)
        summary = json.loads((results / 'reversals.json').read_text())[str(limit)]
        assert (strict, finite) == (summary['did_reverse'], summary['finite_both_directions'])
        reversals[limit] = (strict, finite)
    print(board, 'all-entrant cardinal K checks:', comparisons, 'threshold checks:', len(thresholds),
          'five-point matched reach:', {r: sum(k <= m for k in v) for r, v in five_point.items()},
          'reversals (any, jointly finite):', reversals)


if __name__ == '__main__':
    input_root, result_root = map(Path, sys.argv[1:])
    for b in ('helm', 'openllm'):
        check(input_root, result_root / b, b)
