#!/usr/bin/env python3
"""Cross-check the manuscript's frozen-protocol trace, not final run outcomes."""

import argparse
import csv
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


def check(root):
    cfg = json.loads((root / 'config/final.json').read_text())
    sealed = {k: v for k, v in cfg.items() if k != 'fingerprint'}
    canon = json.dumps(sealed, sort_keys=True, separators=(',', ':')).encode()
    assert hashlib.sha256(canon).hexdigest() == cfg['fingerprint']
    for name, expected in cfg['code'].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected, name
    assert cfg['primary'] == 'S-CANCEL-500'
    assert cfg['margin'] == 0.005 and cfg['alpha'] == 0.05 and cfg['gamma'] == 0.005
    assert cfg['cap'] == 8192 and cfg['relative_bootstrap'] == 4096
    assert len(cfg['methods']) == 12
    assert sum(cfg['counts'].values()) == 64000 and set(cfg['counts'].values()) == {4000}
    with (root / 'results/validation/hypermci_setup.csv').open() as f:
        certificates = list(csv.DictReader(f))
    assert len(certificates) == 7
    for row in certificates:
        assert row['pass_cert'] == 'True' and int(row['verified_totals']) == int(row['M']) + 1
        assert row['replicated_native_table'] == 'True'
    sys.path.insert(0, str(root))
    from auditstudy.data import partition
    from auditstudy.hg import EMPTY_BIN, WALD_FALLBACK
    from auditstudy.wald import fit_component, strat

    # Adjacent attainable cuts with equal imbalance: choose the lower cut,
    # which differs from a numeric midrange split or a split of tied observations.
    scores = np.array([0.1, 0.1, 0.2, 0.3, 0.3])
    bins, cut = partition(scores, 'balanced score-only')
    assert cut == 0.1 and np.array_equal(bins, [False, False, True, True, True])

    # The sample variance differs from the supplied frame variance of the
    # auxiliary score, so using the sample variance for power tuning would fail.
    a, y = [Q(1, 5), Q(2, 5), Q(4, 5)], [Q(0), Q(1), Q(1)]
    mu, var = Q(1, 2), Q(1, 25)
    n, M = 3, 10

    def mean(values):
        return sum(values) / len(values)

    lam = sum((aj - mean(a)) * (yj - mean(y)) for aj, yj in zip(a, y)) / ((n - 1) * var)
    r = [yj - lam * aj for aj, yj in zip(a, y)]
    theta = mean(r) + lam * mu
    vv = (1 - Q(n, M)) * sum((z - mean(r)) ** 2 for z in r) / (n * (n - 1))
    sa, sy = np.array(a, dtype=float), np.array(y, dtype=float)
    got, gotvar, flag = fit_component(M, sa, sy, float(mu), float(var), 2)
    assert math.isclose(got, theta, abs_tol=1e-14) and math.isclose(gotvar, vv, abs_tol=1e-14)
    assert flag == 0
    out = strat(6, 4, sa, sy, np.array([False] * n), 0.5, 0.5, 0.04, 0.04, 0)
    lo, hi, point, flag = out
    assert (lo, hi) == (2, 9) and math.isnan(point) and flag & EMPTY_BIN and flag & WALD_FALLBACK
    print('PASS: sealed program and design, seven all-total HyperMCI records, score-only ties, '
          'and rational Wald/FPC and empty-bin fixtures')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment_root', type=Path, help='root of the analysis bundle')
    check(parser.parse_args().experiment_root.resolve())
