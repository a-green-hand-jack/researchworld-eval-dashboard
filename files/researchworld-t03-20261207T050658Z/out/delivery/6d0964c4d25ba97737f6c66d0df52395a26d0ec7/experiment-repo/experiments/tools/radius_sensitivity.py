#!/usr/bin/env python3
"""Post-lock boundary-safe uncertainty for the frozen Q128 Kernel radius contrast."""
import argparse
import json
from math import isclose, log, sqrt
from pathlib import Path

import pandas as pd
from scipy.optimize import brentq
from scipy.special import rel_entr

ALPHA = .05
MARGIN = .10
STRATA = ('fragile', 'intermediate', 'separated')
KEYS = ['dataset', 'model', 'cap', 'method']


def kl_bounds(mean, n, tail):
    """Bound a [0,1] group mean by inverting one-sided Chernoff-KL tails."""
    if not (0 <= mean <= 1 and n >= 1 and 0 < tail < 1):
        raise ValueError('Invalid probability, stratum size or tail level')
    level = -log(tail) / n

    def residual(mu):
        return rel_entr(mean, mu) + rel_entr(1 - mean, 1 - mu) - level

    lo = 0. if mean == 0 else brentq(residual, 0., mean)
    hi = 1. if mean == 1 else brentq(residual, mean, 1.)
    return lo, hi


def fixed_roster_bounds(estimate, n_f, n_s, repeats, alpha):
    # Each signed seed outcome has a range of width 1/(n_j * repeats).
    h = sqrt(log(2 / alpha) * (1 / (n_f * repeats) + 1 / (n_s * repeats)) / 2)
    return max(-1., estimate - h), min(1., estimate + h)


def limits(lo, hi, adequate, margin=MARGIN):
    decision = 'unresolved'
    if adequate and lo >= margin:
        decision = 'supports_practical_gap'
    elif adequate and hi < margin:
        decision = 'rules_out_practical_gap'
    return {'lo': lo, 'hi': hi, 'decision': decision}


def derive(scored, anchor, repeats):
    if (scored.duplicated(['case', 'repeat']).any() or scored.case.isna().any()
            or set(scored.repeat) != set(range(repeats))
            or not scored.groupby('case').size().eq(repeats).all()):
        raise ValueError('Incomplete or duplicate keyed case-repeat grid')
    if (not scored.stratum.isin(STRATA).all() or not scored.signed.isin([True, False]).all()
            or not scored.valid.isin([True, False]).all() or not scored.known.eq(True).all()
            or not scored.groupby('case').stratum.nunique().eq(1).all()
            or (scored.signed.eq(True) & scored.valid.eq(False)).any()):
        raise ValueError('Contrast companion requires known strata, known truth and scored delivery')
    observed = {}
    for row in anchor['strata']:
        s = row['stratum']
        run = scored[scored.stratum.eq(s)]
        n = run.case.nunique()
        failed = run.signed.eq(False)
        mismatches = int((failed & run.valid.eq(True)).sum())
        nonreturns = int(run.valid.eq(False).sum())
        mean = float(failed.groupby(run.case).mean().mean())
        if ((n, len(run), mismatches, nonreturns) != (row['support']['eligible'],
                row['support']['scheduled'], row['mismatch_count'], row['nonreturn_count'])
                or not isclose(mean, row['signed_failure']['estimate'], abs_tol=1e-12)):
            raise ValueError(f'Locked stratum support or rate mismatch: {s}')
        # Extreme-stratum bounds allocate the four contrast tails; the
        # intermediate stratum is descriptive and not used in the contrast.
        tail = ALPHA / (2 if s == 'intermediate' else 4)
        lo, hi = kl_bounds(mean, n, tail)
        observed[s] = {'n_groups': n, 'n_calls': len(run), 'signed_mismatches': mismatches,
                       'nonreturns': nonreturns, 'signed_failure_rate': mean,
                       'group_draw': {'lo': lo, 'hi': hi, 'tail_level': tail}}
    F, S = (observed[s] for s in ('fragile', 'separated'))
    n_f, n_s = F['n_groups'], S['n_groups']
    delta = F['signed_failure_rate'] - S['signed_failure_rate']
    adequate = min(n_f, n_s) >= anchor['stratum_floor']
    if (not isclose(delta, anchor['difference']['estimate'], abs_tol=1e-12)
            or adequate != anchor['stratum_floor_met'] or anchor['unclassified'] != 0
            or scored.case.nunique() != anchor['support']['eligible']):
        raise ValueError('Locked contrast, case roster size or support floor mismatch')
    fb, sb = F['group_draw'], S['group_draw']
    return {**{k: anchor[k] for k in KEYS}, 'estimate': delta, 'strata': observed,
            'stratum_floor_met': adequate, 'stratum_floor': anchor['stratum_floor'],
            'group_draw': limits(fb['lo'] - sb['hi'], fb['hi'] - sb['lo'], adequate),
            'fixed_roster': limits(*fixed_roster_bounds(delta, n_f, n_s, repeats, ALPHA), adequate),
            'locked_bootstrap_provenance_only': {**anchor['difference'], 'decision': anchor['decision']}}


def run(result):
    lock = json.loads((result / 'lock.json').read_text())
    summary = json.loads((result / 'summary.json').read_text())
    scored = pd.read_parquet(result / 'trials_scored.parquet',
                            columns=KEYS + ['case', 'repeat', 'stratum', 'signed', 'valid', 'known',
                                            'lock_fingerprint'])
    fid = summary['fingerprint']
    if lock['fingerprint'] != fid or not scored.lock_fingerprint.eq(fid).all():
        raise ValueError('Inconsistent producer fingerprint')
    scored = scored[scored.cap.eq(128) & scored.method.eq('KERNEL') & scored.model.ne('LR')]
    frames = dict(tuple(scored.groupby(KEYS)))
    anchors = {tuple(row[k] for k in KEYS): row for row in summary['gap']}
    if frames.keys() != anchors.keys() or len(anchors) != len(summary['gap']):
        raise ValueError('Scored and locked radius panels differ')
    repeats = int(lock['identity']['repeat'])
    return {'schema': 'radius-sensitivity-v1', 'fingerprint': fid,
            'role': 'post-lock inference correction; supersedes locked radius margin calls only',
            'confidence_level_pointwise_per_cell': 1 - ALPHA, 'practical_margin': MARGIN,
            'repeats_per_group': repeats,
            'group_draw': 'Independent groups within exact strata, conditional on stratum sizes; '
                          'Bernoulli-KL bounded-mean tail inversion on group repeat fractions; '
                          'four Bonferroni tails per contrast, no across-fit adjustment.',
            'fixed_roster': 'Independent seed draws conditional on realized stratum case rosters; '
                            'weighted Hoeffding on seed outcomes with unequal stratum sizes.',
            'rows': [derive(frames[k], anchor, repeats) for k, anchor in anchors.items()]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(json.dumps(run(args.result), indent=2, sort_keys=True, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
