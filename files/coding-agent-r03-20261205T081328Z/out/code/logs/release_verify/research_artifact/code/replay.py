#!/usr/bin/env python3
"""Group-held-out retrospective replay of panel policies."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import platform
import resource
import time

import numpy as np
import pandas as pd

from panels import covariance, exact, folds, greedy, onefactor, row_metrics, conditional

SEED = 359531
METRICS = ['mae', 'mse', 'mse_raw', 'fitted_mse', 'n_target', 'n_revealed']
METHODS = ['trace', 'random', 'coverage', 'entropy', 'factor', 'mean', 'unguarded']
REGIMES = ['core', 'open', 'wide', 'thin', 'rowmix']


def rng(*parts):
    return np.random.default_rng(np.random.SeedSequence([SEED, *parts]))


def audit_designs(n, fold, pilot):
    if n == 6:
        return [np.array(s) for s in combinations(range(n), n//2)][:2 if pilot else None]
    g = rng(1, n, fold)
    return [np.sort(g.choice(n, n//2, replace=False)) for _ in range(2 if pilot else 10)]


def summarize_designs(designs, nrows):
    """The intended unit is the test model, averaging valid audits equally."""
    q = np.column_stack([d['n_target'] > 0 for d in designs])
    denom = q.sum(axis=1)
    assert len(denom) == nrows
    ans = {'n_designs': denom}
    for metric in METRICS:
        vals = np.column_stack([d[metric] for d in designs])
        ans[metric] = np.divide(np.where(q, vals, 0.).sum(axis=1), denom,
                                out=np.full(nrows, np.nan), where=denom > 0)
    return ans


def one_design(fit, xt, lower, candidates, auditors, maxk, repseed, pilot, panels_out):
    mu, cov, count, _, ucov, fcov = fit
    target = np.arange(xt.shape[1]) if auditors is None else auditors
    options = [int(s) for s in candidates]
    trace = greedy(cov, options, target, maxk, 'trace')
    entropy = greedy(cov, options, target, maxk, 'entropy')
    guardfree = greedy(ucov, options, target, maxk, 'trace')
    coverage = tuple(sorted(options, key=lambda i: (-count[i], i)))[:maxk]
    gm = rng(2, *repseed)
    rand = [tuple(gm.permutation(options)[:maxk]) for _ in range(3 if pilot else 12)]
    paths = dict(trace=trace, entropy=entropy, unguarded=guardfree, coverage=coverage)
    panels_out['paths'] = {name: [int(s) for s in seq] for name, seq in paths.items()}
    panels_out['auditors'] = None if auditors is None else auditors.tolist()
    if xt.shape[1] != 6:
        panels_out['random_paths'] = [[int(s) for s in seq] for seq in rand]
    scores = {}
    # Cache for coincident panels using the same covariance predictor.
    for k in range(maxk + 1):
        cache = {}
        def metric(panel, type_):
            panel = tuple(sorted(panel))
            key = panel, type_
            if key not in cache:
                out = np.setdiff1d(target, panel) if auditors is None else auditors
                c = {'full': cov, 'factor': fcov, 'unguarded': ucov, 'mean': cov}[type_]
                cache[key] = row_metrics(xt, mu, c, panel, out, lower, use_mean=type_ == 'mean')
            return cache[key]
        for name, path in paths.items():
            scores[name, k] = metric(path[:k], 'unguarded' if name == 'unguarded' else 'full')
        for name in ('factor', 'mean'):
            scores[name, k] = metric(trace[:k], name)
        rsets = list(combinations(options, k)) if xt.shape[1] == 6 else [path[:k] for path in rand]
        rv = [metric(panel, 'full') for panel in rsets]
        scores['random', k] = {key: np.stack([r[key] for r in rv]).mean(axis=0) for key in METRICS}
        if xt.shape[1] == 6:
            opt = exact(cov, options, target, k)
            scores['exact', k] = metric(opt, 'full')
            pred = conditional(cov, trace[:k], target)[1].sum()
            best = conditional(cov, opt, target)[1].sum()
            if best < 1e-12:
                gap = None
            else:
                gap = max(0., float(pred/best - 1.))
            panels_out.setdefault('greedy_gap', []).append(dict(k=k, relative=gap, exact=list(opt)))
    return scores


def run(args):
    ps = time.perf_counter()
    caseframes, logged, meta = [], [], []
    for regime in REGIMES:
        n, maxk, amax = {'core': (24, 16, 12), 'thin': (24, 16, 12), 'rowmix': (24, 16, 12),
                         'open': (6, 5, 3), 'wide': (80, None, 16)}[regime]
        if args.pilot:
            maxk = min(maxk, 2) if maxk is not None else None
            amax = min(amax, 2)
        source = 'openllm' if regime == 'open' else 'mteb'
        df = pd.read_csv(args.data / (source + '.csv'), keep_default_na=False, na_values=[''])
        names = df.columns[3:3 + n].tolist()
        raw = df[names].to_numpy(dtype=float)
        has_data = np.isfinite(raw).any(axis=1)
        df, x = df.loc[has_data], raw[has_data]
        group = df.group.to_numpy()
        f = folds(df.model.to_numpy() if regime == 'rowmix' else group, rng(0, n))
        n_known = np.isfinite(x).sum(axis=1)
        eligible = n_known >= (20 if regime == 'wide' else n)
        for fold in range(1 if args.pilot else 5):
            hx = x[f != fold].copy()
            xt = x[(f == fold) & eligible]
            if regime == 'thin':
                hx[rng(3, n, fold).random(hx.shape) >= .25] = np.nan
            mu, cov, count, overlap = covariance(hx)
            if np.any(count == 0):
                raise RuntimeError('At least one task has no training observations.')
            fit = (mu, cov, count, overlap, covariance(hx, guard=0.)[1], onefactor(cov))
            if not len(xt):
                raise RuntimeError('Test fold has no eligible models.')
            tri = overlap[np.triu_indices(n, 1)]
            meta.append(dict(regime=regime, fold=fold, task_names=names, training_rows=len(hx),
                             training_density=float(np.isfinite(hx).mean()), test_rows=len(xt),
                             test_density=float(np.isfinite(xt).mean()), min_overlap=int(tri.min()),
                             median_overlap=float(np.median(tri)), min_column_count=int(count.min())))
            for endpoint in ('complement', 'audit'):
                if endpoint == 'complement' and maxk is None:
                    continue
                all_cases = {}
                for design, auditors in enumerate([None] if endpoint == 'complement' else audit_designs(n, fold, args.pilot)):
                    candidates = np.arange(n) if auditors is None else np.setdiff1d(np.arange(n), auditors)
                    plan = dict(regime=regime, fold=fold, endpoint=endpoint, design=design)
                    dscores = one_design(fit, xt, 0. if regime == 'open' else -1., candidates, auditors,
                                         maxk if auditors is None else amax,
                                         (n, fold, int(auditors is not None), design), args.pilot, plan)
                    logged.append(plan)
                    for key, values in dscores.items():
                        all_cases.setdefault(key, []).append(values)
                for (method, k), designs in all_cases.items():
                    vals = summarize_designs(designs, len(xt))
                    caseframes.append(pd.DataFrame(dict(regime=regime, fold=fold, endpoint=endpoint, method=method, k=k,
                                        model=df.model.to_numpy()[(f == fold) & eligible],
                                        group=group[(f == fold) & eligible], **vals)))
        print('Completed', regime, flush=True)
    cases = pd.concat(caseframes, ignore_index=True)
    if args.pilot:
        cases = cases.iloc[::1]
    args.out.mkdir(parents=True, exist_ok=True)
    cases.to_parquet(args.out / 'cases.parquet', index=False, compression='zstd')
    (args.out / 'plans.json').write_text(json.dumps(logged, separators=(',', ':')) + '\n')
    (args.out / 'folds.json').write_text(json.dumps(meta, indent=2) + '\n')
    (args.out / 'COMPLETE.json').write_text(json.dumps(dict(pilot=args.pilot, rows=len(cases), seed=SEED,
          wall_s=time.perf_counter()-ps, cpu_s=time.process_time(), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__), indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data/processed'))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--pilot', action='store_true', help='Functional smoke test only; never used for reported results')
    run(p.parse_args())
