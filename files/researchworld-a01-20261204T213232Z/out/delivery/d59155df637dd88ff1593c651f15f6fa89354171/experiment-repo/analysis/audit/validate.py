"""Independent audit on actual leaderboard cases using full reranking.

Open: enumerate all 64 subsets on every matched entrant at 2/5/10 points,
using rankdata recomputed on every singly changed task rather than searchsorted
or pairwise credit formulas. HELM: independently confirm all primary Borda
cases by reranking, replaying the delivered support, and checking the sorted
single-rival impossibility certificate at the previous budget.
"""
import argparse
from collections import Counter
import csv
import gzip
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from .data import load, quantize
from .exact import Board, RULES
from .run import ANCHORS, GRID, Q, dump, lattice_cap, table


def ranks(x):
    return np.rint(2*(rankdata(x, axis=0) - 1)).astype(np.int64)


def validate(p, d):
    x = quantize(d.source, Q)
    n, m = x.shape
    idx = {k: i for i, k in enumerate(d.ids)}
    task_to_j = {k: j for j, k in enumerate(d.tasks)}
    before = ranks(x)
    original = before.sum(axis=1)
    with gzip.open(p / 'entrants.csv.gz', 'rt', encoding='utf-8', newline='') as f:
        cohort = {r['entrant'] for r in csv.DictReader(f) if int(r['matched'])}
    with gzip.open(p / 'primary_cases.csv.gz', 'rt', encoding='utf-8', newline='') as f:
        select = [r for r in csv.DictReader(f) if r['rule'] == 'borda' and
                  (d.board == 'helm' or (r['entrant'] in cohort and int(r['cap']) in ANCHORS))]
    for row in select:
        i = idx[row['entrant']]
        cap = int(row['cap'])
        k = int(row['k']) if row['k'] != '' else None
        u = np.minimum(Q, x[i] + lattice_cap(cap, Q))
        orig_win = int(original[i]) > np.delete(original, i).max()
        full = x.copy()
        full[i] = u
        after = ranks(full)
        delta = after - before
        if d.board == 'openllm':
            masks = (np.arange(2**m)[:,None] >> np.arange(m)) & 1
            totals = masks @ delta.T + original
            wins = totals[:, i] > np.delete(totals, i, axis=1).max(axis=1)
            expected = min(masks.sum(axis=1)[wins], default=None)
            assert k == expected, (row, expected)
        elif k is None:
            assert row['status'] == 'unreachable'
            assert after[i].sum() <= np.delete(after.sum(axis=1), i).max(), row
        elif k == 0:
            assert orig_win, row
        else:
            # Any support of k-1 tasks can improve the margin against a
            # given rival no more than the sorted k-1 largest coefficients.
            changes = delta[i] - delta
            upper = np.sort(changes, axis=1)[:, m-(k-1):].sum(axis=1)
            best_margin = original[i] - original + upper
            assert np.any(np.delete(best_margin, i) <= 0), row
        if k is not None:
            support = [task_to_j[t] for t in row['support'].split('|')] if row['support'] else []
            assert len(set(support)) == k
            updated = x.copy()
            updated[i, support] = u[support]
            totals = ranks(updated).sum(axis=1)
            assert totals[i] - np.delete(totals, i).max() == int(row['replay_margin']) > 0, row
    dump(p / 'independent_borda_validation.json', {'board': d.board, 'cases_checked': len(select),
         'scope': 'all HELM entrants/caps or matched Open entrants at 2/5/10',
         'method': 'full reranking with SciPy rankdata; exhaustive Open subsets; sorted one-rival certificates and direct replay on HELM',
         'failures': 0})
    print(f'{d.board}: independent Borda validation passed {len(select)} cases')


def validate_all_endpoints(p, d):
    """Replay actual all-endpoint outcomes even for already feasible targets."""
    x = quantize(d.source, Q)
    board = Board(x)
    ids = {k: i for i, k in enumerate(d.ids)}
    rosters = {}
    with gzip.open(p / 'entrants.csv.gz', 'rt', encoding='utf-8', newline='') as f:
        for a in csv.DictReader(f):
            r = int(a['mean_rank'])
            stratum = 'mean_1' if r == 1 else 'mean_2_20' if r <= 20 else 'mean_21_100' if r <= 100 else 'mean_101_plus'
            rosters[a['entrant']] = ['all', stratum] + (['matched'] if a['matched'] == '1' else [])
    seen = set()
    tally = Counter()
    unresolved = 0
    changed = 0
    with (gzip.open(p / 'primary_cases.csv.gz', 'rt', encoding='utf-8', newline='') as f,
          table(p / 'all_endpoint_cases.csv.gz', 'board cap entrant rule tasks all_endpoint_reachable all_endpoint_margin certified_status certified_k') as put):
        for a in csv.DictReader(f):
            r, id_, cap = a['rule'], a['entrant'], int(a['cap'])
            key = r, id_, cap
            assert key not in seen and cap in GRID and r in RULES
            seen.add(key)
            i = ids[id_]
            y = np.minimum(Q, x[i]+lattice_cap(cap, Q))
            margin = board.replay(r, i, y)
            reachable = margin > 0
            status = a['status']
            if status == 'optimal':
                assert reachable and 0 <= int(a['k']) <= board.m, a
                changed += margin != int(a['replay_margin'])
            elif status == 'unreachable':
                assert not reachable and margin == int(a['replay_margin']), a
            else:
                assert status == 'unresolved'
                unresolved += 1
            for g in rosters[id_]:
                tally[r, cap, g] += reachable
            put(d.board, cap, id_, r, board.m, int(reachable), margin, status, a['k'])
    assert len(seen) == board.n*len(GRID)*len(RULES)
    with (p / 'reachability.csv').open(newline='', encoding='utf-8') as f:
        for a in csv.DictReader(f):
            if a['budget'] != a['tasks']:
                continue
            key = a['rule'], int(a['cap']), a['group']
            assert int(a['reachable']) <= tally[key] <= int(a['reachable'])+int(a['unresolved']), a
    dump(p / 'all_endpoint_validation.json', {'board': d.board, 'cases_checked': len(seen),
         'unresolved_optimum_cases': unresolved, 'failure_disagreements': 0,
         'optimal_cases_with_different_endpoint_margin': int(changed),
         'method': 'actual full endpoint vectors using independent cardinal and Borda replay; compare to primary certification and rightmost curve totals'})
    print(f'{d.board}: {len(seen)} all-endpoint cases replayed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('board', choices=('helm', 'openllm'))
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--endpoints-only', action='store_true', help='Replay every primary case at full breadth')
    a = p.parse_args()
    d, _ = load(a.inputs, a.board)
    (validate_all_endpoints if a.endpoints_only else validate)(a.output / a.board, d)


if __name__ == '__main__':
    main()
