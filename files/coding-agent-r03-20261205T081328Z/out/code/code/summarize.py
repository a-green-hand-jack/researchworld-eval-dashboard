#!/usr/bin/env python3
"""Cluster-bootstrap fixed out-of-fold case rows; does not refit."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

CONTRASTS = [('trace', m) for m in ('random', 'coverage', 'entropy', 'factor', 'mean', 'unguarded', 'exact')]


def reduce(vals, i, groups):
    sums = np.bincount(i, weights=vals, minlength=groups)
    return sums


def interval(vals, i, weight, sizes):
    boot = (weight @ reduce(vals, i, len(sizes))) / (weight @ sizes)
    return [float(vals.mean()), *np.quantile(boot, [.025, .975])]


def aggregate(run, out, reps):
    manifest = json.loads((run / 'COMPLETE.json').read_text())
    df = pd.read_parquet(run / 'cases.parquet')
    assert len(df) == manifest['rows']
    assert not df.duplicated(['regime', 'endpoint', 'method', 'k', 'model']).any()
    assert df.loc[df.n_designs == 0, 'mae'].isna().all()
    df = df.loc[df.n_designs > 0].copy()
    assert df.mae.notna().all()
    # All methods must evaluate the same rows/designs and, within a case, equal target counts.
    # In deployment the target identities differ despite these counts.
    keys = ['regime', 'endpoint', 'k']
    summaries, contrasts = [], []
    for (r, ep, k), g in df.groupby(keys, sort=True):
        via = {m: sub.sort_values('model').set_index('model') for m, sub in g.groupby('method')}
        ref = via['trace']
        groups, i, sizes = np.unique(ref.group.to_numpy(), return_inverse=True, return_counts=True)
        counts = np.random.default_rng(19407).multinomial(len(groups), np.full(len(groups), 1/len(groups)), size=reps)
        common = dict(regime=r, endpoint=ep, k=k, models=len(ref), groups=len(groups),
                      total_designs=int(ref.n_designs.sum()), mean_target=float(ref.n_target.mean()))
        for method, sub in via.items():
            assert ref.index.equals(sub.index)
            for field in ('fold', 'group', 'n_designs', 'n_target'):
                np.testing.assert_array_equal(ref[field], sub[field])
            est, lo, hi = interval(sub.mae.to_numpy()*100, i, counts, sizes)
            summaries.append(dict(**common, method=method, mae=est, lo=lo, hi=hi,
                                  p90=np.quantile(sub.mae, .9)*100, rmse=np.sqrt(sub.mse.mean())*100,
                                  raw_mse=sub.mse_raw.mean()*10000, fitted_mse=sub.fitted_mse.mean()*10000,
                                  mean_revealed=sub.n_revealed.mean()))
        for a, b in CONTRASTS:
            if b not in via:
                continue
            observed = (via[a].mae - via[b].mae).to_numpy()*100
            est, lo, hi = interval(observed, i, counts, sizes)
            contrasts.append(dict(**common, a=a, b=b, diff=est, lo=lo, hi=hi))
    for ep, sub in df.loc[df.method == 'trace'].groupby('endpoint'):
        a = sub.loc[sub.regime=='thin'].set_index(['k', 'model']).sort_index()
        b = sub.loc[sub.regime=='core'].set_index(['k', 'model']).sort_index()
        assert a.index.equals(b.index) and (a.group == b.group).all()
        for k in a.index.get_level_values('k').unique():
            ax, bx = a.loc[k], b.loc[k]
            groups, i, sizes = np.unique(ax.group.to_numpy(), return_inverse=True, return_counts=True)
            counts = np.random.default_rng(19407).multinomial(len(groups), np.full(len(groups), 1/len(groups)), size=reps)
            diff, lo, hi = interval((ax.mae - bx.mae).to_numpy()*100, i, counts, sizes)
            # Matched audit identifies history thinning independently of different target sets.
            contrasts.append(dict(regime='thin-core', endpoint=ep, k=k, models=len(ax), groups=len(groups),
                                  total_designs=int(ax.n_designs.sum()), mean_target=float(ax.n_target.mean()),
                                  a='trace', b='trace', diff=diff, lo=lo, hi=hi))
    out.mkdir(parents=True, exist_ok=True)
    (pd.DataFrame(summaries)).to_csv(out / 'means.csv', index=False)
    (pd.DataFrame(contrasts)).to_csv(out / 'contrasts.csv', index=False)
    print(f'Validated and aggregated {len(df)} model-level cases, {len(contrasts)} paired contrasts')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--reps', type=int, default=2000)
    a = p.parse_args()
    aggregate(a.run, a.out, a.reps)
