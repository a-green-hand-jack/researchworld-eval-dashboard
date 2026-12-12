#!/usr/bin/env python3
"""Enumerate the R1 synthetic near-null group-draw process; not held-out evidence."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

from radius_sensitivity import ALPHA, MARGIN, kl_bounds


def stress(result):
    keys = ['dataset', 'model', 'cap', 'method', 'case', 'repeat', 'stratum', 'signed']
    scored = pd.read_parquet(result / 'trials_scored.parquet', columns=keys)
    cell = scored.query('dataset=="GC" and model=="GBT" and cap==128 and method=="KERNEL"')
    F, S = (cell[cell.stratum.eq(s)] for s in ('fragile', 'separated'))
    if not F.signed.isin([True, False]).all() or F.duplicated(['case', 'repeat']).any():
        raise ValueError('Known, unique fixture outcomes required')
    p = F.signed.eq(False).groupby(F.case).mean().to_numpy()
    n, m, r = len(p), S.case.nunique(), F.repeat.nunique()
    if (n, m, r) != (65, 28, 16) or not F.groupby('case').size().eq(r).all():
        raise ValueError('Unexpected German Credit stress-test support')
    p_f, p_s = .190, .095
    w = p_f / p.mean()
    if not 0 <= w <= 1:
        raise ValueError('Cannot mix with zero to reach the prescribed mean')
    # Synthetic fragile case risk is a resampled empirical group fraction with
    # probability w, zero otherwise. Given risk, the 16 seeds are iid Bernoulli.
    group = w * binom.pmf(np.arange(r + 1)[None, :], r, p[:, None]).mean(axis=0)
    group[0] += 1 - w
    Fpmf = np.array([1.])
    for _ in range(n):
        Fpmf = np.convolve(Fpmf, group)
    # Each case in the separated stratum has risk 1 with probability p_s and
    # 0 otherwise: all repeats share the same outcome conditional on the case.
    Spmf = binom.pmf(np.arange(m + 1), m, p_s)
    if not (np.isclose(Fpmf.sum(), 1) and np.isclose(Spmf.sum(), 1)):
        raise ValueError('Invalid probability mass function')
    lower = np.array([kl_bounds(j / (n * r), n, ALPHA / 4)[0] for j in range(n * r + 1)])
    upper = np.array([kl_bounds(j / m, m, ALPHA / 4)[1] for j in range(m + 1)])
    false = lower[:, None] - upper[None, :] >= MARGIN
    return {'scope': 'R1 synthetic operating characteristic, enumerated to floating-point precision',
            'n_fragile': n, 'n_separated': m, 'repeats_per_group': r,
            'fragile_empirical_risk_mixture_weight': float(w), 'true_fragile_seed_risk': p_f,
            'true_separated_seed_risk': p_s, 'true_contrast': p_f - p_s,
            'p_observe_all_zero_separated': float(Spmf[0]),
            'corrected_false_clearance_probability': float(Fpmf @ false @ Spmf),
            'corrected_false_clearance_probability_given_all_zero_separated': float(Fpmf @ false[:, 0])}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result', type=Path, required=True)
    print(json.dumps(stress(p.parse_args().result), indent=2))
