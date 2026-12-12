"""Independent design check: reversal sensitivity to the target-selection rule.

Use entrant and reversal-class CSVs from the same tie-correct analysis release.
Run: python review/check_native_mean_slice.py PATH_TO_EXPERIMENT/results
"""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd


def check(root, board):
    e = pd.read_csv(root / f'{board}_entrants.csv').rename_axis('index').reset_index()
    r = pd.read_csv(root / f'{board}_reversal_class.csv')
    ranks = ['mean_rank', 'median_rank', 'borda_rank']
    assert (e[ranks].max(axis=0) <= len(e)).all()
    assert (e[ranks].rank(method='min') == e[ranks]).all().all(), 'Need competition ranks'
    best = e[ranks].min(axis=1)
    primary = e.loc[best.gt(1) & best.le(20)]
    assert set(primary['index']) == set(r['index']) == set(e.loc[e.matched, 'index'])
    data = primary.merge(r, on=['index', 'id'], validate='one_to_one')
    flags = [f'{label}_reversal_{domain}' for domain in ['20', '100'] for label in ['any', 'both_finite']]
    for label, frame in [('union', data), ('native mean ≤20', data[data.mean_rank.le(20)])]:
        print(board, label, f'n={len(frame)}', frame[flags].sum().to_dict())
    print(board, 'full-domain both-feasible reversers’ native mean ranks:',
          data.loc[data.both_finite_reversal_100, 'mean_rank'].sort_values().tolist())


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('results', type=Path)
    args = p.parse_args()
    for name in ['helm', 'openllm']:
        check(args.results, name)
