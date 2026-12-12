"""Design-only interpretation check on analysis owner’s released frontier tables.

Run: python review/check_reversal_onsets.py PATH_TO_EXPERIMENT/results
Requires the entrant CSVs and both reversal_class CSVs from the same commit.
"""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd


def check(results, board):
    r = pd.read_csv(results / f'{board}_reversal_class.csv')
    e = pd.read_csv(results / f'{board}_entrants.csv')
    columns = ['mean_rank', 'median_rank', 'borda_rank']
    # Re-ranking exported rank labels preserves order and ties. This also repairs
    # descending maximum-rank labels in the old primary snapshot for this check.
    best = e[columns].rank(method='min', ascending=True).min(axis=1)
    matched = e.index[(best > 1) & (best <= 20)]
    assert set(matched) <= set(r['index']), 'Re-run inverse evidence on the corrected roster'
    r = r.set_index('index').loc[matched]
    for suffixes in (['both_finite'], ['both_finite', 'one_unreachable']):
        first_caps = {}
        for rule in ['mean', 'median']:
            caps = r[[f'{rule}_less_{s}_cap_100' for s in suffixes]]
            first_caps[rule] = caps.where(caps >= 0).min(axis=1)
        # Finite iff both directions have witnesses. Missing never counts as zero.
        onset = pd.DataFrame(first_caps).max(axis=1, skipna=False) / 10_000
        counts = {u: int((onset <= u).sum()) for u in [10, 20, 25, 30, 40, 50, 100]}
        print(board, suffixes, len(r), 'smallest domain upper cap', onset.min(), 'cumulative counts', counts)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('results', type=Path)
    args = p.parse_args()
    for name in ['helm', 'openllm']:
        check(args.results, name)
