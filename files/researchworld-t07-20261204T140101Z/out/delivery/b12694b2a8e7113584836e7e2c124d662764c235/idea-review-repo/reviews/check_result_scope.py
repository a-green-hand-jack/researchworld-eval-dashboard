"""Independent review check, not a paper result generator.

Run with the pinned reproduction environment:
  PYTHONPATH=/path/to/paper/reproduction OPENBLAS_NUM_THREADS=1 \
    python reviews/check_result_scope.py /path/to/paper/reproduction /path/to/pinned/data/scores
Reads shipped publisher/B=32 cases, verified pinned scores (source rows only for the
alternative gp-IRT weight), and the shipped primary draw count. No fitting or queries.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from joblib import load
import numpy as np
from scorestats import (
    draw_averaged_contrast, group_weighted_values, load_panel, mc95,
    perturbation_interval,
)


def check(root: Path, raw: Path) -> None:
    inventory = json.loads((root / 'design/inventory.json').read_text())
    draws = json.loads((root / 'summary/primary.json').read_text())['draws']
    by_benchmark = {}
    frequencies = []
    for path in sorted((root / 'cases/publisher').iterdir()):
        panels, score_worse, gap_worse = [], [], []
        matrix = load(raw / f'{path.name}.jbl')
        for fold in sorted(path.glob('fold*')):
            p = load_panel(fold, path.name, 'publisher', 32, inventory)
            source = matrix[p.source]
            bias2 = json.loads((fold / 'fit.json').read_text())['bias_mae_half_items'] ** 2
            weighted_raw, imputed = p.pred['irt_anchor'], p.pred['pirt_anchor']

            def blend(var):
                denom = bias2 + var / (32 * 4)
                w = bias2 / denom if denom else 0.
                return w * weighted_raw + (1. - w) * imputed

            locked = blend(source.var(axis=0, ddof=1).mean())
            np.testing.assert_allclose(locked, p.pred['gpirt_anchor'], rtol=0., atol=1e-13)
            p.pred['gpirt_within_row'] = blend(source.var(axis=1, ddof=1).mean())
            panels.append(p)
            score_worse.extend(p.mechanism['audit_joint__score_variance'] > p.mechanism['row_score_bias'] ** 2)
            gap_worse.extend(p.mechanism['audit_joint__gap_variance'] > p.mechanism['pair_gap_bias'] ** 2)
        by_benchmark[path.name] = panels
        frequencies.append([np.mean(score_worse), np.mean(gap_worse)])
        print('variance exceeds squared error:', path.name, np.round(frequencies[-1], 4),
              'denominators:', len(score_worse), len(gap_worse))
    print('macro fraction:', np.mean(frequencies, axis=0))
    for comparator in ('gpirt_anchor', 'gpirt_within_row'):
        methods = ('audit_joint', comparator)
        for drop in ('', 'qwen'):
            point = draw_averaged_contrast(by_benchmark, *methods, draws, drop=drop)[0]
            jackknife = draw_averaged_contrast(by_benchmark, *methods, draws, drop=drop, leave_one=True)[0]
            values = group_weighted_values(by_benchmark, methods, draws, n_boot=4000,
                                           group_key='publisher-primary', drop=drop)['MACRO']
            intervals = perturbation_interval(values[methods[0]] - values[methods[1]], (.0125, .9875))
            half = mc95(jackknife)
            print(comparator, drop or 'all', 'draws', draws, 'point', point,
                  'publisher interval', intervals, 'MC expansion', intervals + np.c_[-half, half])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reproduction', type=Path)
    parser.add_argument('raw_scores', type=Path)
    arguments = parser.parse_args()
    check(arguments.reproduction, arguments.raw_scores)
