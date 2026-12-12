"""Run a disjoint pilot or the full, non-adaptive audit. See provenance/protocol.md."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import time

for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[k] = '1'

import numpy as np
from sklearn.metrics import accuracy_score, roc_auc_score
from threadpoolctl import threadpool_limits, threadpool_info
from datasets import DATA, MODELS, KEY, FILES, get_files, setup, fit
from game import Game, ForestExact, reduce_vertices, make_paths

BUDGETS = (2, 8, 32, 128)
METHODS = ('iid', 'reverse')


def paths_for(rng, p):
    iid = make_paths(rng, max(BUDGETS), p)
    rev = np.stack((iid[:len(iid)//2], iid[:len(iid)//2, ::-1]), axis=1).reshape(iid.shape)
    return np.stack((iid, rev))


def cell(dat, mod, raw, out, pilot):
    start, cpu = time.perf_counter(), time.process_time()
    x, y, ids, cols, cats, train, test, perm, bi, features = setup(raw, dat)
    selected = perm[:4] if pilot else perm[4:100]
    reps = 4 if pilot else 32
    assert len(selected) == (4 if pilot else 96)
    assert not set(bi).intersection(test)
    d, m = DATA.index(dat), MODELS.index(mod)
    model = fit(dat, mod, x, y, cols, cats, train)
    if mod == 'logistic':
        model.verify(x[test])
        pred = model.predict_proba(x[test])
    else:
        pred = model.predict_proba(x[test])[:, 1]
    p = x.shape[1]
    game = Game(model, x[bi])
    forest = None if game.linear else ForestExact(model, x[bi])
    audit_predictions = dict(zip(ids[test], pred))
    estimates = np.empty((len(selected), 2, len(BUDGETS), 2, reps, p))
    refs = np.empty((len(selected), p))
    fs = np.empty(len(selected))
    t_shape = (min(8, len(selected)), 2, len(BUDGETS), 3)
    timings = np.empty(t_shape)
    exactt, samplingt = 0., 0.
    for i, j in enumerate(selected):
        t = time.perf_counter()
        c = game.case(x[j])
        refs[i] = c.logistic_exact() if forest is None else forest.exact(x[j])
        fs[i] = c.full
        np.testing.assert_allclose(c.full, audit_predictions[ids[j]], atol=1e-13, rtol=0)
        np.testing.assert_allclose(refs[i].sum(), c.full - game.empty, atol=1e-11, rtol=0)
        if pilot and p <= 10:
            v = c.values(np.arange(1 << p))
            np.testing.assert_allclose(reduce_vertices(v, p), refs[i], atol=1e-12, rtol=0)
            # An independent all-permutation check is performed on synthetic fixtures.
        exactt += time.perf_counter() - t
        t = time.perf_counter()
        paths = np.empty((2, reps, 2, max(BUDGETS), p), dtype=np.int32)
        for s in range(2):
            for r in range(reps):
                # Common permutations across model classes for the same dataset/row.
                rng = np.random.default_rng([KEY, d, int(ids[j]), s, r, 3])
                paths[s, r] = paths_for(rng, p)
        vals = c.marginals(paths.reshape(-1, p), cache=True).reshape(paths.shape)
        for k, b in enumerate(BUDGETS):
            estimates[i, :, k] = vals[..., :b, :].mean(axis=-2).transpose(2, 0, 1, 3)
        np.testing.assert_allclose(estimates[i].sum(axis=-1), c.full - game.empty, atol=1e-11, rtol=0)
        samplingt += time.perf_counter() - t
        if i < t_shape[0]:
            # Warm fitted model/cache in RAM, cold *coalition* cache per explanation.
            # Order randomized to reduce system-load drift; seed generation included.
            trng = np.random.default_rng([KEY, d, m, int(ids[j]), 4])
            order = trng.permutation(t_shape[1]*t_shape[2]*t_shape[3])
            for ix in order:
                method, k, r = np.unravel_index(ix, t_shape[1:])
                rng = np.random.default_rng([KEY, d, int(ids[j]), method, k, r, 5])
                n = BUDGETS[k]
                t = time.perf_counter()
                # Freshly evaluate the baseline in timing, rather than amortize it.
                q = Game(model, x[bi]).case(x[j])
                pp = make_paths(rng, n if method == 0 else n // 2, p)
                if method:
                    pp = np.stack((pp, pp[:, ::-1]), axis=1).reshape(n, p)
                q.marginals(pp, cache=False).mean(axis=0)
                timings[i, method, k, r] = (time.perf_counter() - t) * 1e3
        if i == 0 or (i+1) % 16 == 0:
            print(f'{dat}/{mod}: {i+1}/{len(selected)} ({time.perf_counter()-start:.1f} s)', flush=True)
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f'{dat}_{mod}.npz'
    tmp = dst.with_suffix('.tmp.npz')
    np.savez_compressed(tmp, reference=refs, estimate=estimates, test_ids=ids[selected],
                        timing_ms=timings, bg_ids=ids[bi], time_ids=ids[selected[:t_shape[0]]],
                        f_x=fs, base=game.empty, train_ids=ids[train], heldout_ids=ids[test],
                        heldout_y=y[test], heldout_pred=pred, pilot_ids=ids[perm[:4]],
                        budget=BUDGETS, methods=METHODS, features=features)
    tmp.replace(dst)
    meta = dict(data=dat, model=mod, pilot=pilot, seed=KEY, reps=reps,
                n=len(y), p=p, positives=int(y.sum()), audit_n=len(selected),
                train_n=len(train), test_n=len(test), bg_n=len(bi), auc=roc_auc_score(y[test], pred),
                accuracy=accuracy_score(y[test], pred>=.5),
                wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu,
                exact_wall_seconds=exactt, cached_sampling_wall_seconds=samplingt,
                timed_runs_per_case=t_shape[1]*t_shape[2]*t_shape[3], time_n=t_shape[0],
                sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    dst.with_suffix('.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(dat, mod, 'done', round(meta['wall_seconds'], 2), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--raw', type=Path, default=Path('data/raw'))
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--data', choices=DATA, nargs='+', default=DATA)
    p.add_argument('--models', choices=MODELS, nargs='+', default=MODELS)
    a = p.parse_args()
    if a.output.exists() and any(a.output.iterdir()):
        raise FileExistsError(f'Use a fresh output directory: {a.output}')
    get_files(a.raw)
    a.output.mkdir(parents=True, exist_ok=True)
    requested = [f'{d}_{m}' for d in a.data for m in a.models]
    with threadpool_limits(limits=1):
        meta = dict(system=platform.platform(), python=platform.python_version(),
                    cpu_model=next(v.split(':', 1)[1].strip() for v in Path('/proc/cpuinfo').read_text().splitlines() if v.startswith('model name')),
                    affinity=len(os.sched_getaffinity(0)), threadpools=threadpool_info(),
                    requested=requested, pilot=a.pilot, budgets=BUDGETS, methods=METHODS,
                    inputs=FILES, cmd=__import__('sys').argv)
        (a.output/'launch.json').write_text(json.dumps(meta, indent=2) + '\n')
        for dat in a.data:
            for mod in a.models:
                cell(dat, mod, a.raw, a.output, a.pilot)
        (a.output/'COMPLETE').write_text('\n'.join(requested) + '\n')


if __name__ == '__main__':
    main()
