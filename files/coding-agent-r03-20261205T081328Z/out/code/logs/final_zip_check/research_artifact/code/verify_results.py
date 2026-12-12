#!/usr/bin/env python3
"""Independently check paper contrasts and one full raw-score-to-loss prediction."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from math import fsum, isclose
from pathlib import Path

import numpy as np
import pandas as pd


def check_headline(cases, contrasts, regime, budget):
    sub = cases.loc[(cases.regime == regime) & (cases.endpoint == 'audit') & (cases.k == budget)]
    ps = [{row.model: row for row in sub.loc[sub.method == m].itertuples()} for m in ('trace','random')]
    assert ps[0].keys() == ps[1].keys()
    groups = defaultdict(list)
    for model, a in ps[0].items():
        b = ps[1][model]
        assert (a.fold, a.group, a.n_target, a.n_designs) == (b.fold, b.group, b.n_target, b.n_designs)
        groups[a.group].append(100*(a.mae - b.mae))
    idx = sorted(groups)
    n_model = sum(len(g) for g in groups.values())
    est = fsum(fsum(g) for g in groups.values()) / n_model
    published = contrasts.loc[(contrasts.regime == regime) & (contrasts.endpoint == 'audit') & (contrasts.k == budget)
                              & (contrasts.a == 'trace') & (contrasts.b == 'random')].iloc[0]
    assert (published.models, published.groups) == (n_model,len(groups))
    assert isclose(est, published['diff'], abs_tol=1e-10)
    probs = np.repeat(1/len(idx), len(idx))
    draws = np.random.default_rng(19407).multinomial(len(idx), probs, size=2000)
    sz = np.array([len(groups[g]) for g in idx]); sums = np.array([fsum(groups[g]) for g in idx])
    lo, hi = np.quantile((draws * sums).sum(axis=1)/(draws * sz).sum(axis=1), [.025,.975])
    np.testing.assert_allclose([lo,hi], [published.lo,published.hi], rtol=0, atol=1e-10)
    print(f'{regime}/audit/k={budget}: {n_model} models in {len(idx)} clusters, {est:.8f} [{lo:.8f}, {hi:.8f}]')


def check_open_row(cases, plans, data):
    oc = cases.query('regime == "open" and endpoint == "audit" and k == 2 and method == "trace"')
    target_row = oc.sort_values('model').iloc[37]
    in_fold = oc[oc.fold == target_row.fold]
    df = pd.read_csv(data / 'openllm.csv').set_index('model')
    assert set(df.index) == set(oc.model)
    mask = df.index.isin(in_fold.model)
    hx = df.loc[~mask, df.columns[2:]].to_numpy()
    obs = df.loc[target_row.model, df.columns[2:]].to_numpy(dtype=float)
    r = np.corrcoef(hx.T) * (.98*len(hx)/(len(hx)+20))
    r += np.diag(1-r.diagonal())
    e, vec = np.linalg.eigh(r)
    r = (vec * np.maximum(e, .02)) @ vec.T
    scale = np.maximum(.005, hx.std(axis=0)) / np.sqrt(r.diagonal())
    cov = r * np.outer(scale, scale)
    mu = hx.mean(axis=0)
    maes, rng_maes = [], []
    for p in plans:
        if (p['regime'], p['endpoint'], p['fold']) != ('open', 'audit', target_row.fold):
            continue
        t = p['auditors']
        allowed = sorted(set(range(6)) - set(t))
        s = p['paths']['trace'][:2]
        assert not set(t).intersection(s)
        def loss(panel):
            ix = np.ix_(panel, panel)
            m = mu[t] + cov[np.ix_(t,panel)] @ np.linalg.solve(cov[ix], obs[panel]-mu[panel])
            return np.abs(obs[t] - np.clip(m, 0, 1)).mean()
        maes.append(loss(s))
        rng_maes.append(np.mean([loss(list(q)) for q in combinations(allowed,2)]))
    control = cases.query('regime == "open" and endpoint == "audit" and k == 2 and method == "random"')
    control = control.loc[control.model == target_row.model].iloc[0]
    assert len(maes)==target_row.n_designs==20
    np.testing.assert_allclose([np.mean(maes), np.mean(rng_maes)], [target_row.mae,control.mae], atol=1e-12, rtol=0)
    print(f'Raw-score independent prediction, 20 common audits, matches saved Trace and exhaustive Uniform for {target_row.model}')


def main(run, data):
    cases = pd.read_parquet(run / 'cases.parquet')
    contrasts = pd.read_csv(run / 'summary/contrasts.csv')
    plans = json.loads((run / 'plans.json').read_text())
    check_headline(cases, contrasts, 'core', 4)
    check_headline(cases, contrasts, 'open', 2)
    check_open_row(cases, plans, data)
    wide = cases.query('regime == "wide" and endpoint == "audit" and k == 16 and method == "trace"')
    assert len(wide)==225 and (wide.n_designs==10).all() and wide.n_revealed.mean()<16 and wide.n_target.mean()>0
    print(f'Wide: {wide.n_revealed.mean():.6f} realized reveals in {len(wide)} model cases at 16 attempts')
    means = pd.read_csv(run / 'summary/means.csv')
    for reg, end, maximum in [('core','complement',16),('open','complement',5),('thin','audit',12),('wide','audit',16)]:
        q = means.query('regime == @reg and endpoint == @end and method == "trace"').sort_values('k')
        assert list(q.k)==list(range(maximum+1))
        hits = q.loc[q.hi<=5, 'k']
        print(f'{reg}/{end}: first upper-limit crossing {hits.iloc[0] if len(hits) else "None"}')
    equal = contrasts.query('regime=="core" and endpoint=="audit" and k==12 and b=="random"').iloc[0]
    assert max(abs(equal['diff']),abs(equal.lo),abs(equal.hi))<1e-12


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, default=Path('results/main'))
    p.add_argument('--data', type=Path, default=Path('data/processed'))
    a = p.parse_args()
    main(a.run,a.data)
