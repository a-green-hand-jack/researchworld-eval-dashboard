"""Bounded case-fraction sensitivity of the fixed .95 joint operating target."""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import logsumexp
from scipy.stats import binom
from threadpoolctl import threadpool_limits

from .analyze import TARGET, cell_keys, errors
from .data import SOURCES
from .run import MODELS

TAIL = .025
# Prespecified equal-weight mixture: no optimization over observed bets.
BET_FRACTIONS = np.arange(1, 200, dtype=np.float64) / 200
LOG_CUTOFF = -np.log(TAIL)


def log_e_above(x, p):
    """Evidence against E[X] <= p, x being independent bounded case means.

    Each product of independent factors 1-t+t*X_i/p has expectation at
    most one under its null (by AM-GM even with unequal means averaging
    at most p). So does the equal-weight mixture over t.
    """
    v = np.log1p(BET_FRACTIONS[:, None] * (x[None, :] / p - 1))
    return float(logsumexp(v.sum(axis=1)) - np.log(len(BET_FRACTIONS)))


def lower_bound(x):
    """Invert the monotone e-test for a conservative 97.5% lower limit."""
    eps = np.finfo(float).eps
    if log_e_above(x, eps) <= LOG_CUTOFF:
        return 0.
    return float(brentq(lambda p: log_e_above(x, p) - LOG_CUTOFF, eps, 1., xtol=1e-13))


def bounded_case(x, target=TARGET):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1 or len(x) == 0 or not np.all((0 <= x) & (x <= 1)) or not 0 < target < 1:
        raise ValueError('Need nonempty, finite case fractions in [0,1] and an interior target')
    lo, hi = lower_bound(x), 1. - lower_bound(1. - x)
    e_above = log_e_above(x, target)
    e_below = log_e_above(1. - x, 1. - target)
    label = 'above' if e_above > LOG_CUTOFF else 'below' if e_below > LOG_CUTOFF else 'not_resolved'
    return lo, hi, label, e_above, e_below


def rare_failure_null(n):
    """Exact rejection probabilities on the binary case-fraction example.

    The percentile column uses the ideal case-bootstrap quantile (without
    finite bootstrap simulation error), plus the delivered zero-event fixes.
    The example is illustrative; bounded-case validity follows from Markov.
    """
    prob_failure = 1. - TARGET
    k = np.arange(n + 1)
    bootstrap_lo = 1. - binom.ppf(1. - TAIL, n, k/n)/n
    bootstrap_hi = 1. - binom.ppf(TAIL, n, k/n)/n
    bootstrap_lo[0], bootstrap_hi[-1] = TAIL**(1/n), 1. - TAIL**(1/n)
    log_e_a, log_e_b = [], []
    for nf in k:
        x = np.concatenate([np.zeros(nf), np.ones(n - nf)])
        log_e_a.append(log_e_above(x, TARGET))
        log_e_b.append(log_e_above(1.-x, 1.-TARGET))
    pmf = binom.pmf(k, n, prob_failure)
    a, b = bootstrap_lo > TARGET, bootstrap_hi < TARGET
    c, d = np.array(log_e_a) > LOG_CUTOFF, np.array(log_e_b) > LOG_CUTOFF
    return dict(n_cases=n, success_null=TARGET, alpha_per_tail=TAIL,
                ideal_bootstrap_above_failures=k[a].tolist(),
                ideal_bootstrap_false_above=float(pmf[a].sum()),
                ideal_bootstrap_false_below=float(pmf[b].sum()),
                bounded_case_above_failures=k[c].tolist(),
                bounded_case_false_above=float(pmf[c].sum()),
                bounded_case_false_below=float(pmf[d].sum()))


def calibrate(runs, summary):
    baseline = pd.read_csv(summary).query('metric == "joint"').set_index(
        ['dataset', 'model', 'method', 'cap_interior'])
    if not baseline.index.is_unique:
        raise ValueError('Duplicate configurations in bootstrap baseline')
    rows = []
    for ds, name in itertools.product(SOURCES, MODELS):
        with np.load(runs / f'{ds}_{name}.npz', allow_pickle=False) as z:
            m = json.loads(str(z['meta']))
            if m['pilot'] or m['n_audit'] != 192 or m['dataset'] != ds or m['model'] != name:
                raise ValueError(f'Incorrect archive for {ds}/{name}')
            score, ref = z['phi'], z['phi_ref']
            for k, (q, p) in enumerate(zip(z['caps'], z['pairs'])):
                for j, method in enumerate(z['methods']):
                    success = errors(score[:, k, j], ref[:, None, :])[0]['joint']
                    x = success.mean(axis=1)
                    lo, hi, rule, e_up, e_down = bounded_case(x)
                    b = baseline.loc[(ds, name, method, q)]
                    if not np.isclose(x.mean(), b['estimate'], rtol=0, atol=1e-9):
                        raise ValueError(f'Joint estimate changed for {ds}/{name}/{method}/{q}')
                    rows.append(dict(**cell_keys(m, method, q, p), cases=len(x), repeats=success.shape[1],
                                     estimate=float(x.mean()), cases_any_failure=int((x < 1).sum()),
                                     cases_no_success=int((x == 0).sum()),
                                     bootstrap_lo=b.lo, bootstrap_hi=b.hi, bootstrap_rule=b.target_95_rule,
                                     bounded_lo=lo, bounded_hi=hi, bounded_rule=rule,
                                     log_e_above=e_up, log_e_below=e_down,
                                     rule_changed=rule != b.target_95_rule))
    if len(rows) != len(baseline):
        raise ValueError('Completed calibration size does not match bootstrap baseline')
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs', type=Path, required=True)
    p.add_argument('--summary', type=Path, required=True, help='Existing summary.csv')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        df = calibrate(a.runs, a.summary)
    df.to_csv(a.out / 'operating_calibration.csv', index=False, float_format='%.10g')
    overview = []
    for p, sub in df.groupby('path_pairs_nominal', sort=True):
        row = dict(path_pairs_nominal=int(p), configurations=len(sub), changed=int(sub.rule_changed.sum()))
        for approach in ('bootstrap', 'bounded'):
            hist = sub[approach + '_rule'].value_counts()
            row.update({f'{approach}_{r}': int(hist.get(r, 0)) for r in ('above', 'below', 'not_resolved')})
        overview.append(row)
    pd.DataFrame(overview).to_csv(a.out / 'operating_calibration_overview.csv', index=False)
    diagnostic = rare_failure_null(int(df.cases.iloc[0]))
    (a.out / 'operating_null_check.json').write_text(json.dumps(diagnostic, indent=2) + '\n')
    print(pd.DataFrame(overview).to_string(index=False))
    print(json.dumps(diagnostic, indent=2))


if __name__ == '__main__':
    main()
