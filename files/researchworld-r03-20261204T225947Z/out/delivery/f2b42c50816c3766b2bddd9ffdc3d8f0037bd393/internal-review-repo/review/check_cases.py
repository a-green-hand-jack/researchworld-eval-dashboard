"""Audit final-paper headline estimates from archived cells, without analysis/src imports.

Usage: python review/check_cases.py <unpacked-case-work> <paper-root> [mteb|oll]
Accepts a regenerated OLL work directory as well as the shipped MTEB trace.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd


def score_rows(case, ds):
    prepared = case / 'prepared'
    meta = pd.read_csv(prepared / f'{ds}_rows.csv')
    matrix = np.load(prepared / f'{ds}_matrix.npy')
    family = meta.family.to_numpy()
    verified = meta.verified_group.fillna('').to_numpy()
    fits = sorted((case / 'runs' / ds).glob('*/*/*/fit.json'))
    ks = 2 if ds == 'oll' else 4
    assert len(fits) == 30
    scores, gain, trial = [], [], []
    for path in fits:
        fit = json.loads(path.read_text())
        tr, te = np.asarray(fit['train']), np.asarray(fit['test'])
        reg, seed = fit['regime'], fit['seed']
        assert not set(te) & set(tr)
        for split, its in fit['inner_folds'].items():
            for inner in its:
                i, j = inner['train'], inner['val']
                assert (set(i) | set(j)) <= set(tr) and not set(i) & set(j)
                if split == 'blocked':
                    assert not set(family[i]) & set(family[j])
        if reg == 'blocked':
            assert not set(family[tr]) & set(family[te])
        trial.extend((seed, reg, int(row), len(tr)) for row in te)
        siblings = (verified[te, None] == verified[tr]).any(axis=1) & (verified[te] != '')
        panels = pd.read_parquet(path.with_name('panels.parquet'))
        with np.load(path.with_name('predictions.npz')) as z:
            truth, preds, mu, cov = (z[name] for name in ('truth', 'prediction', 'mean', 'cov'))
            np.testing.assert_equal(z['row'], te)
            np.testing.assert_equal(truth, matrix[te])
        for r in panels.itertuples(index=False):
            use = (r.protocol == 'budget' and r.policy == 'family_tail' and r.decoder == 'cov'
                   or r.protocol == 'common' and r.k in {0, ks} and r.decoder in {'cov', 'median', 'ridge'})
            if not use:
                continue
            ts = [int(v) for v in r.target.split(',') if v]
            ps = [int(v) for v in r.panel.split(',') if v]
            assert len(set(ps)) == r.k and not set(ps) & set(ts)
            if r.protocol == 'common':
                assert ts == fit['targets'][r.rotation]['targets']
            else:
                assert set(ts) == set(range(matrix.shape[1])) - set(ps)
            y = truth[:, ts]
            p = preds[r.pred_idx][:, ts]
            n = np.isfinite(y).sum(axis=1)
            err = 100 * np.abs(p-y)
            assert n.sum() == r.target_cells
            avail = np.isfinite(truth[:, ps])
            bits = avail @ (2**np.array(ps, dtype=int))
            for t, row in enumerate(te):
                scores.append((seed, reg, r.protocol, r.rotation, r.policy, r.decoder, r.k, r.draw, row,
                               family[row], siblings[t], int(n[t]), int(avail[t].sum()), int(bits[t]),
                               np.nanmean(err[t]) if n[t] else np.nan,
                               100*np.nanmean(np.abs(y[t]-mu[ts])) if n[t] else np.nan))
            if r.protocol != 'common' or r.policy != 'pooled' or r.decoder != 'cov' or r.k != ks:
                continue
            s, j = ps[:-1], ps[-1]
            z = np.flatnonzero((n > 0) & avail.all(axis=1))
            for i in z:
                ty = [t for t in ts if np.isfinite(truth[i, t])]
                xs = truth[i, s] - mu[s]
                a = np.linalg.solve(cov[np.ix_(s, s)], xs)
                b = np.linalg.solve(cov[np.ix_(s, s)], cov[s, j])
                cross = cov[ty, j] - cov[np.ix_(ty, s)] @ b
                var = cov[j, j] - cov[j, s] @ b
                resid = truth[i, ty] - mu[ty] - cov[np.ix_(ty, s)] @ a
                update = (cross / var) * (truth[i, j] - mu[j] - cov[j, s] @ a)
                gain.append((seed, reg, family[te[i]], te[i], len(ty), 1e4*np.mean(cross**2/var),
                             1e4*np.mean(resid**2-(resid-update)**2), 2e4*np.mean(resid*update),
                             1e4*np.mean(update**2)))
    trials = pd.DataFrame(trial, columns=['seed', 'regime', 'row', 'ntrain'])
    assert not trials.duplicated(['seed', 'regime', 'row']).any()
    assert (trials.groupby(['seed', 'regime']).size() == len(meta)).all()
    assert trials.ntrain.nunique() == 1
    return (pd.DataFrame(scores, columns=['seed','regime','protocol','rotation','panel','dec','k','draw','row',
                                         'family','sibling','n','returns','bits','mae','empty']),
            pd.DataFrame(gain, columns=['seed','regime','family','row','n','fitted','realized','align','cost']))


def collapse(f, fields):
    return (f.groupby(['family','row','seed'])[fields].mean().groupby(['family','row']).mean()
            .groupby('family').mean())


def boot(n):
    return np.random.default_rng(7919).integers(n, size=(5000, n))


def tail(x):
    n = x.shape[-1]
    mass = n/4
    weights = np.clip(mass-np.arange(n), 0, 1) / mass
    return np.sort(x, axis=-1)[..., ::-1] @ weights


def same(x, y):
    np.testing.assert_allclose(x, y, atol=4e-8, rtol=1e-8)


def assess(case, paper, ds):
    score, gain = score_rows(case, ds)
    cs = score[score.protocol == 'common']
    keys = ['family','row','seed','rotation']
    selectors = {'random': ('random','cov'), 'pooled': ('pooled','cov'), 'tail': ('family_tail','cov'),
                 'fmean': ('family_mean','cov'), 'rmean': ('row_mean','cov'), 'median': ('median','median'),
                 'empty': ('mean','cov'), 'ridge': ('family_tail','ridge'), 'pooled_ridge': ('pooled','ridge')}
    conditions = {f'{reg}_{label}': cs[(cs.regime == reg) & (cs.panel == panel) & (cs.dec == dec)]
                  for reg in ('row','blocked') for label, (panel, dec) in selectors.items()}
    table = pd.concat({key: f.groupby(keys).mae.mean() for key, f in conditions.items() if len(f)}, axis=1)
    matches = {
        'H1_row': [('row_random','row_pooled')], 'H1_blocked': [('blocked_random','blocked_pooled')],
        'H1_interaction': [('row_random','row_pooled'), ('blocked_pooled','blocked_random')],
        'H2_validation': [('blocked_rmean','blocked_fmean')], 'H2_tail': [('blocked_fmean','blocked_tail')],
        'P_empty_vs_tail': [('blocked_empty','blocked_tail')], 'P_median_vs_tail': [('blocked_median','blocked_tail')],
        'P_random_vs_tail': [('blocked_random','blocked_tail')], 'P_pooled_vs_tail': [('blocked_pooled','blocked_tail')],
        'C_pooled_cov_vs_ridge': [('blocked_pooled','blocked_pooled_ridge')],
        'C_family_tail_cov_vs_ridge': [('blocked_tail','blocked_ridge')],
    }
    expected = pd.read_csv(paper / 'analysis/results/contrasts.csv').query('dataset == @ds')
    sib = conditions['row_pooled'].set_index(keys).sibling.reindex(table.index)
    for name, terms in matches.items():
        selections = [('all', table)]
        if name.startswith('H1'):
            selections.append(('row_fit_verified_sibling', table.loc[sib]))
        for scope, w in selections:
            fields = sorted(set(v for pair in terms for v in pair))
            observed = w.dropna(subset=fields)
            g = collapse(observed.reset_index(), fields)
            for metric in ['mae'] if name.startswith('H1') else ['mae','absolute_tail_mae']:
                d = boot(len(g))
                observed_metric = np.mean if metric == 'mae' else tail
                if metric == 'mae':
                    reps = sum((g[a]-g[b]).to_numpy()[d].mean(axis=1) for a,b in terms)
                else:
                    reps = sum(tail(g[a].to_numpy()[d])-tail(g[b].to_numpy()[d]) for a,b in terms)
                val = sum(observed_metric(g[a].to_numpy())-observed_metric(g[b].to_numpy()) for a,b in terms)
                ref = expected.query('contrast == @name and scope == @scope and metric == @metric').iloc[0]
                same([val, *np.quantile(reps,[.025,.975])], ref[['estimate','lo','hi']].to_numpy(float))
                assert len(g) == ref.family_n and len(observed) == ref.row_events
    budgets = score[score.protocol == 'budget']
    supports = budgets.groupby('k').n.agg(['sum','size',lambda s: s.gt(0).mean()])
    fam = {k: collapse(f, ['mae','empty']) for k, f in budgets.groupby('k')}
    arr = np.column_stack([g.mae for g in fam.values()])
    point = arr.mean(axis=0)
    offset = max(0, np.quantile((point - arr[boot(len(arr))].mean(axis=1)).max(axis=1), .95))
    reference = pd.read_csv(paper/'analysis/results/budget.csv').query('dataset == @ds').set_index('k').sort_index()
    same(reference.mae, point)
    same(reference.simultaneous_upper_95, point + offset)
    same(reference.target_cell_events, supports['sum'])
    same(reference.scorable_row_fraction, supports.iloc[:,2])
    same(reference.matched_empty_mae, [g['empty'].mean() for g in fam.values()])
    same(reference.absolute_tail_mae, [tail(g.mae.to_numpy()) for g in fam.values()])
    thresholds = pd.read_csv(paper/'analysis/results/budget_thresholds.csv').query('dataset == @ds')
    for r in thresholds.itertuples(index=False):
        enough = (point + offset <= r.tolerance_points) & (supports.iloc[:,2].to_numpy() >= .95)
        first = min(reference.index[enough], default=np.nan)
        same(first, r.qualifying_tested_k)
    gains = pd.read_csv(paper/'analysis/results/gain.csv').query('dataset == @ds')
    for reg, cases in gain.groupby('regime'):
        g = collapse(cases, ['fitted','realized','align','cost'])
        g['gap'] = g.fitted-g.realized
        same(g.realized, g['align']-g.cost)
        for x,y in [('fitted','predicted_gain'),('realized','realized_gain'),('align','alignment'),
                    ('cost','update_cost'),('gap','forecast_minus_realized')]:
            ref = gains.query('regime == @reg and metric == @y').iloc[0]
            reps = g[x].to_numpy()[boot(len(g))].mean(axis=1)
            same([g[x].mean(), *np.quantile(reps,[.025,.975])], ref[['estimate','lo','hi']].to_numpy(float))
            assert (len(g), cases.row.nunique(), len(cases), cases.n.sum()) == (
                ref.family_n, ref.row_n, ref.row_events, ref.target_cell_events)
            assert (g.realized < 0).sum() == ref.families_negative_realized
    print(ds, 'rows/families:', score.row.nunique(), score.family.nunique(), 'trace entries read:', len(score))
    print('fixed-target intervals and per-family tails match; conditional budget band and gain reconstruction match')
    print(reference[['mae','matched_empty_mae','simultaneous_upper_95','target_cell_events']].to_string())


if __name__ == '__main__':
    assess(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) == 4 else 'mteb')
