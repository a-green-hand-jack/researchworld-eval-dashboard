#!/usr/bin/env python3
"""Run fixed-protocol experiments; output compact prediction archives."""
import os
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[name] = '1'

from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import time

import joblib
import numpy as np
from sklearn.model_selection import GroupKFold, KFold

from download import BENCHES, OPEN, ROOT
from methods import (ItemCurves, aipw, balanced_blocks, block_cov, block_panel, block_weights,
                     cluster_anchors, difference, embedding, ridge, srs_cov)

SEED = 671842
BUDGETS = (16, 32, 64)
REPS = 48
DESIGNS = ('difficulty', 'score', 'joint')
METHODS = ('SRS', 'SRS-diff', 'SRS-ridge', 'AIPW', 'SRS-Xfit', 'Anchors', '2PL-blend', 'Diff-strat',
           'Diff-Xfit', 'Score-block', 'Joint-raw', 'Joint-block', 'Joint-Xfit')
REGIMES = ('row', 'owner', 'frontier')


def seed(*values):
    return int(np.random.SeedSequence([SEED, *values]).generate_state(1)[0])


def load(bench):
    x = joblib.load(ROOT / f'data/{bench}.jbl')
    assert x.ndim == 2 and np.all((x == 0) | (x == 1))
    x = x.astype(np.uint8)
    groups = None
    if bench in OPEN:
        names = joblib.load(ROOT / f'data/{bench}_models.jbl')
        assert len(names) == len(x)
        # Keep all released rows; owner blocking keeps repeated IDs together.
        groups = np.array([name.split('/', 1)[0].lower() for name in names])
    return x, groups


def splits(x, groups, dataset):
    for i, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=seed(dataset, 1)).split(x)):
        yield 'row', i, tr, te
    if groups is not None:
        for i, (tr, te) in enumerate(GroupKFold(5).split(x, groups=groups)):
            assert not set(groups[tr]) & set(groups[te])
            yield 'owner', i, tr, te
    # Outcome-defined stress test, not a deployable splitting rule.
    order = np.argsort(x.sum(1), kind='stable')
    cut = (4 * len(x)) // 5
    yield 'frontier', 0, np.sort(order[:cut]), np.sort(order[cut:])


def diag(data, mu, block_sets, budget, counts):
    d = data.astype(np.float64)
    r = d - mu
    a, b = np.triu_indices(len(d), 1)
    gaps = np.abs(counts[a] - counts[b])
    keep = (gaps > 0) & (100 * gaps <= 2 * d.shape[1])
    a, b = a[keep], b[keep]

    def summary(cov):
        v = np.diag(cov)
        independent = v[a] + v[b]
        return [v.mean(), (independent - 2*cov[a,b]).mean() if len(a) else np.nan,
                independent.mean() if len(a) else np.nan]

    return np.array([summary(srs_cov(d, budget)), summary(srs_cov(r, budget)),
                     *[summary(block_cov(r, blocks)) for blocks in block_sets.values()]])


def run(task):
    bench, regime, split, train, test, output, reps, budgets = task
    started = time.monotonic()
    x, groups = load(bench)
    source = x[train].astype(np.float32)
    tgt = x[test]
    ns, n = source.shape
    mu = source.mean(0).astype(np.float64)
    g = seed(BENCHES.index(bench), REGIMES.index(regime), split, 20)
    emb_score = embedding(source, g, 0.)
    emb_joint = embedding(source, g, .5)
    curves = ItemCurves(source)
    param = curves.params
    param = (param - param.mean(0)) / np.maximum(param.std(0), 1e-12)
    rng = np.random.default_rng(g)
    perms = np.stack([rng.permutation(n)[:max(budgets)] for _ in range(reps)])
    uniforms = rng.random((reps, max(budgets)))
    src_y = source.astype(np.float64).mean(1)
    counts = tgt.sum(1).astype(int)
    src_count = source.sum(1).astype(int)
    data = dict(train=train, test=test, n=n, counts=counts, reps=reps, g=g,
                budgets=budgets, methods=METHODS, designs=DESIGNS)

    for k in budgets:
        key = str(k)
        assert k < n
        blocks = {name: balanced_blocks(e, k) for name, e in
                  zip(DESIGNS, (mu[:, None], emb_score, emb_joint))}
        weights = {name: block_weights(v) for name, v in blocks.items()}
        fold = np.arange(k) % 2
        refs = {name: curves.prepare_crossfit(blocks[name], fold) for name in ('difficulty', 'joint')}
        ix_a, w_a = cluster_anchors(source.T, k, seed(g,k,0))
        ix_p, w_p = cluster_anchors(param, k, seed(g,k,1))
        # Access target responses only via the respective method's queried columns.
        obs_anchors, obs_2pl = tgt[:, ix_a], tgt[:, ix_p]
        anchor_pred = obs_anchors @ w_a
        pl_pred = .5 * (obs_2pl @ w_p + curves.pirt(obs_2pl, ix_p))
        pred = np.empty((reps, len(METHODS), len(test)))
        panels = np.empty((reps, 6, k), dtype=np.int32)
        for j in range(reps):
            i = perms[j, :k]
            d, s, p = [block_panel(v, uniforms[j,:k]) for v in blocks.values()]
            panels[j] = [i, ix_a, ix_p, d, s, p]
            if j == 0:
                assert all(len(np.unique(v)) == k for v in panels[j])
            raw, diffobs, scoreobs, jointobs = [tgt[:, v] for v in (i, d, s, p)]
            uniform = np.full(k, 1/k)
            wd, ws, wp = (weights[name] for name in DESIGNS)
            pred[j] = [raw.mean(1), difference(raw, i, uniform, mu), ridge(source[:, i], raw, src_y),
                       aipw(source[:,i], raw, src_y, n), curves.srs_crossfit(raw, i),
                       anchor_pred, pl_pred, difference(diffobs, d, wd, mu),
                       curves.crossfit(diffobs, d, wd, fold, refs['difficulty']),
                       difference(scoreobs, s, ws, mu), jointobs @ wp,
                       difference(jointobs, p, wp, mu),
                       curves.crossfit(jointobs, p, wp, fold, refs['joint'])]
        assert np.all(np.isfinite(pred))
        data[f'pred_{key}'] = pred
        data[f'panels_{key}'] = panels
        # Oracle diagnostics only after predictions, not used for decisions.
        data[f'diag_test_{key}'] = diag(tgt, mu, blocks, k, counts)
        data[f'diag_source_{key}'] = diag(source, mu, blocks, k, src_count)
        for name, bl in blocks.items():
            labels = np.empty(n, dtype=np.int16)
            for h, ix in enumerate(bl):
                labels[ix] = h
            data[f'blocks_{name}_{key}'] = labels
    data['elapsed_seconds'] = time.monotonic()-started
    fp = output / f'{bench}__{regime}__{split}.npz'
    np.savez_compressed(fp, **data)
    return bench, regime, split, float(data['elapsed_seconds'])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--out', type=Path, default=ROOT / 'results/predictions')
    parser.add_argument('--reps', type=int, default=REPS)
    parser.add_argument('--budgets', nargs='+', type=int, default=BUDGETS)
    parser.add_argument('--benches', nargs='+', choices=BENCHES, default=BENCHES)
    parser.add_argument('--regimes', nargs='+', choices=REGIMES, default=REGIMES)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tasks = []
    for b in args.benches:
        x, groups = load(b)
        for regime, i, train, test in splits(x, groups, BENCHES.index(b)):
            if regime in args.regimes:
                tasks.append((b, regime, i, train, test, args.out, args.reps, tuple(args.budgets)))
    print(f'{len(tasks)} tasks on {args.jobs} processes; {args.reps} replications', flush=True)
    start = time.monotonic()
    with ProcessPoolExecutor(args.jobs) as pool:
        for b, r, i, seconds in pool.map(run, tasks, chunksize=1):
            print(f'{b:15s} {r:8s} {i} {seconds:7.2f}s', flush=True)
    print(f'Wall time: {time.monotonic() - start:.2f}s', flush=True)


if __name__ == '__main__':
    main()
