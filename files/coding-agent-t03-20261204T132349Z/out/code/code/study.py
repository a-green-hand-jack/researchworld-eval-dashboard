#!/usr/bin/env python3
"""Deterministic study pipeline. Run with BLAS and OpenMP limited to one thread."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import json
from math import comb
import platform
import time
from zipfile import ZipFile

from folktables import ACSIncome
import numpy as np
import pandas as pd
from scipy.io import arff
from scipy.linalg import helmert
from scipy.special import expit
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = ROOT / 'results' / 'raw'
NAMES = ('pima', 'acs', 'german')
MODELS = ('lr', 'mlp', 'gbt')
METHODS = ('perm', 'kernel')
PATHS = (4, 16, 64)
SEED = 601290
B = 8


def rng(*keys):
    return np.random.default_rng(np.random.SeedSequence([SEED, *keys]))


def load(name):
    if name == 'german':
        tab = pd.read_csv(DATA / 'german.data', sep=r'\s+', header=None)
        fields = ['checking', 'duration', 'history', 'purpose', 'amount', 'savings',
                  'employment', 'installment', 'personal', 'debtors', 'residence',
                  'property', 'age', 'plans', 'housing', 'existing', 'job',
                  'dependents', 'phone', 'foreign']
        X = tab.iloc[:, :-1].set_axis(fields, axis=1)
        return X, (tab[20] == 2).to_numpy(), list(X.select_dtypes('number').columns), None
    if name == 'acs':
        with ZipFile(DATA / 'csv_pal.zip') as z, z.open('psam_p01.csv') as f:
            pums = pd.read_csv(f, low_memory=False)
        # Modern Census relationship-to-householder coding; keep the 2024 values.
        X, y, _ = ACSIncome.df_to_pandas(pums.rename(columns={'RELSHIPP': 'RELP'}))
        X = X.rename(columns={'RELP': 'RELSHIPP'}).fillna(-1).reset_index(drop=True)
        return X, y.to_numpy().ravel().astype(bool), ['AGEP', 'SCHL', 'WKHP'], 100
    tab, _ = arff.loadarff(DATA / 'diabetes.arff')
    tab = pd.DataFrame(tab)
    X = tab.drop(columns='class')
    return X, (tab['class'] == b'tested_positive').to_numpy(), list(X.columns), None


def train(di, cases):
    name = NAMES[di]
    X, y, nums, rare = load(name)
    train_ids, test_ids = train_test_split(np.arange(len(X)), test_size=.30,
                                            stratify=y, random_state=SEED + di)
    cat = [c for c in X.columns if c not in nums]
    # One transformer per variable, preserving group order and boundaries.
    encoder = ColumnTransformer([(f'f{i}', StandardScaler() if c in nums else
                                  OneHotEncoder(sparse_output=False, min_frequency=rare,
                                                handle_unknown='infrequent_if_exist'), [c])
                                 for i, c in enumerate(X.columns)])
    Xt = encoder.fit_transform(X.iloc[train_ids])
    Xe = encoder.transform(X.iloc[test_ids])
    groups = np.concatenate([np.repeat(i, s.stop - s.start) for i, s in
                             enumerate(encoder.output_indices_[f'f{k}'] for k in range(X.shape[1]))])
    assert len(groups) == Xt.shape[1]
    train_y, test_y = y[train_ids], y[test_ids]
    model = [LogisticRegression(max_iter=500, random_state=SEED),
             MLPClassifier(hidden_layer_sizes=(24,), early_stopping=True,
                           n_iter_no_change=12, max_iter=250, random_state=SEED),
             HistGradientBoostingClassifier(max_iter=48, max_leaf_nodes=15,
                                            min_samples_leaf=15, learning_rate=.1,
                                            early_stopping=False, random_state=SEED)]
    scores = []
    for m in model:
        start = time.perf_counter()
        m.fit(Xt, train_y)
        fit_seconds = time.perf_counter() - start
        p = m.predict_proba(Xe)[:, 1]
        scores.append(dict(auc=roc_auc_score(test_y, p), accuracy=accuracy_score(test_y, p > .5),
                           fit_seconds=fit_seconds, iterations=np.asarray(m.n_iter_).item()))
    case_ids = rng(1, di).choice(len(Xe), size=cases, replace=False)
    bg_ids = rng(2, di).choice(len(Xt), size=B, replace=False)
    metadata = dict(dataset=name, n=len(X), d=X.shape[1], encoded_d=Xt.shape[1],
                    positive=float(y.mean()), n_train=len(Xt), n_test=len(Xe),
                    groups=list(X.columns), case_ids=test_ids[case_ids].tolist(),
                    bg_ids=train_ids[bg_ids].tolist(), scores=dict(zip(MODELS, scores)))
    return model, Xe[case_ids], Xt[bg_ids], groups, metadata


class Game:
    """Fixed empirical marginal game in probability units. Masks are raw groups."""
    def __init__(self, model, x, donors, groups):
        self.model, self.x, self.donors, self.groups = model, x, donors, groups
        self.d = int(max(groups) + 1)
        self.empty = self.model.predict_proba(donors)[:, 1].mean()
        # Repeat full coalition over donor rows to enforce the same counted budget.
        self.full = self.model.predict_proba(np.broadcast_to(x, donors.shape))[:, 1].mean()

    def __call__(self, masks):
        hybrid = np.where(masks[:, None, self.groups], self.x, self.donors)
        p = self.model.predict_proba(hybrid.reshape(-1, len(self.x)))[:, 1]
        return p.reshape(len(masks), len(self.donors)).mean(axis=1)


def perm_draw(g, paths, random):
    d = g.d
    straight = np.argsort(random.random((paths//2, d)), axis=1)
    p = np.stack((straight, straight[:, ::-1]), axis=1).reshape(paths, d)
    masks = np.argsort(p, axis=1)[:, None, :] < np.arange(1, d)[None, :, None]
    v = g(masks.reshape(-1, d)).reshape(paths, d-1)
    delta = np.diff(np.column_stack((np.full(paths, g.empty), v, np.full(paths, g.full))), axis=1)
    return np.take_along_axis(delta, np.argsort(p, axis=1), axis=1)


@lru_cache(None)
def kernel_design(d):
    k = np.arange(1, d)
    w = 1 / (k * (d-k))
    return w / w.sum(), helmert(d).T


def kernel_draw(g, paths, random):
    d = g.d
    m = paths * (d - 1)
    probs, _ = kernel_design(d)
    k = random.choice(d-1, m//2, p=probs) + 1
    base = np.argsort(random.random((m//2, d)), axis=1) < k[:, None]
    masks = np.stack((base, ~base), axis=1).reshape(m, d)
    return masks, g(masks)


def kernel_fit(g, draw, start, end):
    _, Q = kernel_design(g.d)
    masks, v = draw
    idx = slice(start*(g.d-1), end*(g.d-1))
    a, b = masks[idx].astype(float), v[idx] - g.empty
    center = (g.full - g.empty) / g.d
    z, _, rank, _ = np.linalg.lstsq(a @ Q, b - center*a.sum(axis=1), rcond=None)
    return center + Q @ z, rank


def exact(g, chunk=2048):
    # Weight each coalition's value positively for included features and negatively otherwise.
    d = g.d
    weights = np.array([1/(d*comb(d-1, k)) for k in range(d)])
    pos, neg = np.r_[0., weights], np.r_[weights, 0.]
    phi = np.zeros(d)
    for start in range(0, 2**d, chunk):
        ids = np.arange(start, min(2**d, start+chunk), dtype=np.uint32)
        mask = ((ids[:, None] >> np.arange(d, dtype=np.uint32)) & 1).astype(bool)
        y = g(mask) - g.empty
        sizes = mask.sum(axis=1)
        phi += y @ np.where(mask, pos[sizes, None], -neg[sizes, None])
    return phi


def reference(g, di, mi, ci, paths, anchors):
    if g.d <= 10:
        a = exact(g)
        return np.stack((a, a)), a
    half = []
    for h in range(2):
        random = rng(3, di, mi, ci, h)
        draws = [perm_draw(g, min(128, paths-i), random).sum(axis=0)
                 for i in range(0, paths, 128)]
        half.append(np.sum(draws, axis=0) / paths)
    return np.stack(half), exact(g) if ci < anchors else np.full(g.d, np.nan)


_STATE = None


def evaluate(job):
    mi, ci = job
    di, models, cases, donors, groups, seeds, ref_paths, anchors = _STATE
    m, x = models[mi], cases[ci]
    cpu = time.process_time()
    g = Game(m, x, donors, groups)
    refs, anchor = reference(g, di, mi, ci, ref_paths, anchors)
    ref_cpu = time.process_time() - cpu
    est = np.empty((len(METHODS), len(PATHS), seeds, g.d))
    halves = np.empty((len(METHODS), 2, seeds, g.d))
    ranks = np.zeros((len(PATHS), seeds), dtype=int)
    for si in range(seeds):
        draws = perm_draw(g, PATHS[-1], rng(4, di, mi, ci, 0, si))
        for j, p in enumerate(PATHS):
            est[0, j, si] = draws[:p].mean(axis=0)
        mid = PATHS[-1]//2
        halves[0, :, si] = [draws[:mid].mean(axis=0), draws[mid:].mean(axis=0)]
        draw = kernel_draw(g, PATHS[-1], rng(4, di, mi, ci, 1, si))
        for j, p in enumerate(PATHS):
            est[1, j, si], ranks[j, si] = kernel_fit(g, draw, 0, p)
        halves[1, :, si] = [kernel_fit(g, draw, a, b)[0] for a, b in ((0, mid), (mid, 2*mid))]
    # Standalone timings on the first 24 sampled cases; order randomized within case.
    timing = np.full((len(METHODS), len(PATHS), 3), np.nan)
    if ci < 24:
        for i, j, k in rng(5, di, mi, ci).permutation(np.indices(timing.shape).reshape(3, -1).T):
            start = time.perf_counter_ns()
            game = Game(m, x, donors, groups)
            random = rng(6, di, mi, ci, i, j, k)
            p = PATHS[j]
            if i == 0:
                _ = perm_draw(game, p, random).mean(axis=0)
            else:
                _ = kernel_fit(game, kernel_draw(game, p, random), 0, p)[0]
            timing[i, j, k] = (time.perf_counter_ns() - start) / 1e6
    delta = g.full-g.empty
    eps = np.max(np.abs(np.r_[est.sum(axis=-1).ravel(), refs.sum(axis=-1)] - delta))
    return est, halves, refs, anchor, ranks, timing, eps, [ref_cpu, time.process_time()-cpu]


def run(di, args):
    global _STATE
    start = time.perf_counter()
    models, cases, donors, groups, meta = train(di, args.cases)
    _STATE = di, models, cases, donors, groups, args.seeds, args.ref_paths, args.anchors
    jobs = [(mi, ci) for mi in range(len(MODELS)) for ci in range(len(cases))]
    print(f'{NAMES[di]}: {meta["n"]} rows, {len(groups)} encoded columns, start {len(jobs)} jobs', flush=True)
    if args.jobs == 1:
        output = list(map(evaluate, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            output = []
            for j, o in enumerate(pool.map(evaluate, jobs, chunksize=1), 1):
                output.append(o)
                if j % 30 == 0:
                    print(f'{NAMES[di]} {j}/{len(jobs)} at {time.perf_counter()-start:.1f}s', flush=True)
    names = ('est', 'halves', 'refs', 'anchor', 'ranks', 'timing', 'efficiency', 'cpu')
    arrays = {k: np.stack(v).reshape(len(MODELS), len(cases), *np.asarray(v[0]).shape)
              for k, v in zip(names, zip(*output))}
    dest = OUT / (NAMES[di] + '.npz')
    np.savez_compressed(dest, **arrays)
    meta.update(params=vars(args), seed=SEED, B=B, paths=PATHS, models=MODELS, methods=METHODS,
                wall_seconds=time.perf_counter()-start, machine=platform.platform())
    dest.with_suffix('.json').write_text(json.dumps(meta, indent=2)+'\n')
    print(f'Saved {dest} in {meta["wall_seconds"]:.1f}s', flush=True)


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--datasets', nargs='+', choices=NAMES, default=NAMES)
    ap.add_argument('--cases', type=int, default=120)
    ap.add_argument('--seeds', type=int, default=32)
    ap.add_argument('--ref-paths', type=int, default=8192)
    ap.add_argument('--anchors', type=int, default=3)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--output', type=str, default=str(OUT))
    args = ap.parse_args()
    assert args.ref_paths > 0 and args.ref_paths % 2 == 0
    assert args.seeds > 0 and args.seeds % 2 == 0
    OUT = Path(args.output)
    OUT.mkdir(exist_ok=True, parents=True)
    with threadpool_limits(limits=1):
        for name in args.datasets:
            run(NAMES.index(name), args)


if __name__ == '__main__':
    main()
