"""Post-outcome all-policy deployment bands from sealed row losses; never refits."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .extract import dump, read
from .fetch import sha256
from .policies import METHODS
from .reduce import NBOOT, PP, boot_components


def family_table(rows, design):
    """Require the exact design cohort at every method/budget, not just its size."""
    cols = ['fold', 'row', 'family', 'row_id']
    expected = {
        (f['fold'], i, design['lineage'][i], design['row_ids'][i])
        for f in design['folds'] for i in f['complete_test']
    }
    budgets = list(range(design['max_k'] + 1))
    keys = [(method, k) for method in sorted(METHODS) for k in budgets]
    grouped = rows.groupby(['method', 'k'], sort=True, observed=True)
    if list(grouped.indices) != keys:
        raise ValueError(f"{design['suite']}: incomplete or unexpected deployment grid")
    for key, v in grouped:
        if len(v) != len(expected) or set(v[cols].itertuples(index=False, name=None)) != expected:
            raise ValueError(f'{key}: unexpected complete-replay support')
        if not np.isfinite(v['se']).all() or not (v['se'] >= 0).all():
            raise ValueError(f'{key}: missing or invalid row-average squared error')
        if not (v['n_attempt'] > 0).all() or not (v['n_scored'] == (len(design['tasks']) - key[1]) * v['n_attempt']).all():
            raise ValueError(f'{key}: target-cell count does not match exact-k deployment')
    fam = rows.groupby(['family', 'method', 'k'], sort=True, observed=True)['se'].mean().unstack(['method', 'k'])
    if list(fam.columns) != keys or fam.isna().any().any():
        raise ValueError(f"{design['suite']}: not a complete paired family matrix")
    return fam, expected, budgets


def bands(fam):
    mse = fam.to_numpy()
    center = PP * np.sqrt(mse.mean(axis=0))
    samples = PP * np.sqrt(boot_components(tuple(fam.index), mse))
    if not np.isfinite(samples).all():
        raise ValueError('nonfinite bootstrap; no failed draws may be ignored')
    sd = samples.std(axis=0, ddof=1)
    standardized = np.divide(np.abs(samples - center), sd, out=np.zeros_like(samples), where=sd > 0)
    crit = float(np.quantile(standardized.max(axis=1), .95))
    return center, np.maximum(0., center - crit*sd), center + crit*sd, sd, crit


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--results', type=Path, required=True, help='validated reduction output directory')
    p.add_argument('--design', type=Path, default=Path('data/design'))
    args = p.parse_args()
    out = args.results
    metadata = read(out/'summary_provenance.json')
    inputs = {k: sha256(out/k) for k in ('curves.json', 'row_losses.parquet')}
    if any(metadata['outputs'][k] != h for k, h in inputs.items()):
        raise ValueError('row loss or curve digest differs from validated reduction')
    curves = {(r['suite'], r['method'], r['k']): r for r in read(out/'curves.json') if r['regime'] == 'deploy'}
    suite_bands = []
    for suite in ('mteb', 'oll'):
        design = read(args.design / f'{suite}_splits.json')
        filt = [('suite', '=', suite), ('regime', '=', 'deploy'), ('method', '!=', 'MEAN')]
        rows = pd.read_parquet(out/'row_losses.parquet', filters=filt,
                               columns=['method', 'k', 'fold', 'row', 'family', 'row_id', 'se', 'n_attempt', 'n_scored'])
        fam, support, budgets = family_table(rows, design)
        center, lower, upper, sd, crit = bands(fam)
        expected_centers = np.array([curves[suite, method, k]['rmse_pp'] for method, k in fam.columns])
        np.testing.assert_allclose(center, expected_centers, rtol=0., atol=5e-12)
        for j, (method, k) in enumerate(fam.columns):
            registered = curves[suite, method, k]['sim_upper_pp']
            if registered is not None and upper[j] < registered - 5e-12:
                raise ValueError(f'{suite}/{method}/{k}: widened band narrower than the designated band')
        cells = [dict(method=method, k=int(k), rmse_pp=center[j], lower_pp=lower[j], upper_pp=upper[j],
                      bootstrap_sd_pp=sd[j], target_cells_per_model=len(design['tasks'])-int(k))
                 for j, (method, k) in enumerate(fam.columns)]
        decisions = []
        for method in sorted(METHODS):
            a = [c for c in cells if c['method'] == method]
            for tol in (1., 2., 5.):
                kp = next((c['k'] for c in a if c['rmse_pp'] <= tol), None)
                ku = next((c['k'] for c in a if c['upper_pp'] <= tol), None)
                verdict = ('exploratory_supported_crossing' if ku is not None else
                           'not_achieved_in_tested_range' if all(c['lower_pp'] > tol for c in a) else 'unresolved')
                decisions.append(dict(method=method, tolerance_pp=tol, first_point_k=kp, first_supported_k=ku,
                                      first_supported_upper_pp=None if ku is None else a[ku]['upper_pp'], decision=verdict))
        suite_bands.append(dict(suite=suite, complete_rows=len(support), families=len(fam), family_ids=fam.index.tolist(),
                                methods=sorted(METHODS), tested_k=budgets, band_cells=len(cells),
                                critical_max_abs_standardized=crit, cells=cells, decisions=decisions))
    dump(out/'exploratory_frontier.json', dict(
        status='post_outcome_exploratory_not_a_change_to_registered_C-K',
        estimand='family-macro RMSE on each policy’s own deployment complement, given saved cross-fitted forecasts',
        multiplicity_scope='all non-MEAN deployment policies × all tested k within each suite; not across suites or target regimes',
        bootstrap='10,000 shared multinomial family resamples; two-sided 95% maximum absolute standardized RMSE deviation',
        bootstrap_draws=NBOOT, forecast_fingerprint=metadata['fingerprint'], source_sha256=inputs, suites=suite_bands))


if __name__ == '__main__':
    main()
