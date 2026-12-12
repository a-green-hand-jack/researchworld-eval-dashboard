#!/usr/bin/env python3
"""Post-freeze thin-bin diagnostic: force the tuned Wald constant slope to zero.

Does not change the locked producer, audit keys, inference endpoints, or exports.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from auditstudy.data import CELLS, get_raw, partition
from auditstudy.hg import CROSSED, WALD_FALLBACK, WALD_SINGULAR
from auditstudy.run import METHODS, shard_path, validate_shard
from auditstudy.wald import strat


def check(config, draws, data):
    cell, method = 'S-THIN-50', 'STRATPPI-TUNED-WALD'
    cfg = json.loads(config.read_text())
    scores, labels, _ = get_raw(cell, data)
    bins, _ = partition(scores, CELLS[cell]['partition'])
    M, n, K = len(scores), CELLS[cell]['n'], int(labels.sum())
    low, high = scores[~bins], scores[bins]
    assert len(np.unique(high)) == 1
    common = (len(low), len(high))
    frozen_stats = low.mean(), high.mean(), low.var(), high.var()
    constant_stats = low.mean(), high[0], low.var(), 0.0
    j, N = METHODS.index(method), cfg['counts'][cell]
    deployed, forced, deployed_flags, forced_flags = [], [], [], []
    for start in range(0, N, cfg['shard']):
        stop = min(start + cfg['shard'], N)
        with validate_shard(shard_path(draws, cell, start, stop), cell, start, stop,
                            cfg['fingerprint'], M, n) as raw:
            for idx, old, flag in zip(raw['idx'], raw['fit'][:, j], raw['flags'][:, j], strict=True):
                args = (*common, scores[idx], labels[idx], bins[idx])
                replay = strat(*args, *frozen_stats, 2)
                assert np.array_equal(replay[:3], old, equal_nan=True) and replay[3] == flag
                counterfactual = strat(*args, *constant_stats, 2)
                deployed.append(old)
                deployed_flags.append(flag)
                forced.append(counterfactual[:3])
                forced_flags.append(counterfactual[3])
    A, B = np.array(deployed), np.array(forced)
    F, G = np.array(deployed_flags), np.array(forced_flags)
    a_pp, b_pp = 100 * (A[:, 1] - A[:, 0]) / M, 100 * (B[:, 1] - B[:, 0]) / M
    info = {'fingerprint': cfg['fingerprint'], 'cell': cell, 'method': method, 'n_pairs': N,
            'computed_constant_bin_variance': float(frozen_stats[-1]),
            'max_endpoint_count_abs_diff': float(np.max(abs(A[:, :2] - B[:, :2]))),
            'endpoint_differences': int(np.count_nonzero(np.any(A[:, :2] != B[:, :2], axis=1))),
            'max_width_abs_diff_pp': float(np.max(abs(a_pp - b_pp))),
            'mean_width_deployed_pp': float(a_pp.mean()), 'mean_width_forced_zero_pp': float(b_pp.mean())}
    for name, flag in [('wald_singular', WALD_SINGULAR), ('undefined_variance_fallback', WALD_FALLBACK),
                       ('crossed', CROSSED)]:
        info[name] = [int(np.count_nonzero(f & flag)) for f in (F, G)]
    for name, compare in [('coverage', lambda v: (v[:, 0] <= K) & (K <= v[:, 1])),
                          ('below', lambda v: v[:, 1] < K), ('above', lambda v: v[:, 0] > K)]:
        a, b = compare(A), compare(B)
        assert np.array_equal(a, b), name
        info[name] = [int(a.sum()), int(b.sum())]
    assert info['max_width_abs_diff_pp'] < 1e-12
    assert info['undefined_variance_fallback'][0] == info['undefined_variance_fallback'][1]
    return info


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path('config/final.json'))
    parser.add_argument('--draws', type=Path, default=Path('results/draws'))
    parser.add_argument('--data-dir', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.config, args.draws, args.data_dir), indent=2))
