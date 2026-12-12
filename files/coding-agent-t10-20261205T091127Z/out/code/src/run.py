"""Run the locked protocol; one compressed file per completed design cell."""
import argparse
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import platform
import resource
import time
import zipfile

import numpy as np
from scipy.stats import nchypergeom_fisher
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from intervals import ALPHA, METHODS, all_intervals

WINE_SHA = '3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4'
FIT_SEED = 97531
PRIMARY_SEED = 681204
PILOT_SEED = 681205
R = 10_000

@dataclass(frozen=True)
class Cohort:
    name: str
    M: tuple[int, int]
    K: tuple[int, int]
    sizes: tuple[int, ...]
    design: str = 'srs'


def wine(path, out):
    if hashlib.sha256(path.read_bytes()).hexdigest() != WINE_SHA:
        raise ValueError('UCI archive digest mismatch')
    with zipfile.ZipFile(path) as z:
        arrays = {c: np.loadtxt(io.BytesIO(z.read(f'winequality-{c}.csv')),
                               delimiter=';', skiprows=1) for c in ('white', 'red')}
    white = arrays['white']
    perm = np.random.default_rng(FIT_SEED).permutation(len(white))
    train = white[perm[:1600]]
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(train[:, :-1], train[:, -1] >= 6)
    cut = np.median(model.decision_function(train[:, :-1]))
    specs = []
    for c, ids in [('white', np.sort(perm[1600:])), ('red', np.arange(len(arrays['red'])))]:
        test = arrays[c][ids]
        truth = test[:, -1] >= 6
        logit = model.decision_function(test[:, :-1])
        f = logit >= cut
        M = tuple(map(int, np.bincount(f.astype(int), minlength=2)))
        K = tuple(map(int, np.bincount(f[truth].astype(int), minlength=2)))
        np.savez_compressed(out/f'wine_{c}_cohort.npz', row_id=ids, truth=truth,
                            binary_prediction=f, logit=logit, cut=cut,
                            white_training_ids=perm[:1600])
        specs.append(Cohort(c, M, K, (60, 240)))
    return specs


def draw(c, n, r, seed):
    """Exactly the count law of random slot selection; cohort never regenerated."""
    rng = np.random.default_rng(seed)
    M, K = c.M, c.K
    n1 = (np.zeros(r, dtype=int) if c.design == 'quota'
          else rng.hypergeometric(M[1], M[0], n, size=r))
    ns = np.column_stack((n-n1, n1))
    xs = np.zeros_like(ns)
    for h in range(2):
        eligible = ns[:, h] > 0
        if c.design == 'biased':
            xs[eligible, h] = nchypergeom_fisher.rvs(M[h], K[h], ns[eligible, h], 4., random_state=rng)
        elif M[h] > 0:
            xs[eligible, h] = rng.hypergeometric(K[h], M[h]-K[h], ns[eligible, h])
    j = np.arange(n)[None, :]
    fp = (ns[:, 1]-xs[:, 1])[:, None]
    res = np.where(j < fp, -1, np.where(j < fp+xs[:, 0, None], 1, 0)).astype(np.int8)
    return ns, xs, rng.permuted(res, axis=1)


def all_specs(wine_specs):
    bal = (400, 400)
    return [Cohort('perfect', bal, (0, 400), (40, 120)),
            Cohort('strong', bal, (20, 380), (40, 120, 400)),
            Cohort('moderate', bal, (100, 300), (40, 120, 400)),
            Cohort('edge', bal, (112, 288), (40, 120, 400)),
            Cohort('null', bal, (200, 200), (40, 120, 400)),
            Cohort('reverse', bal, (380, 20), (40, 120)),
            Cohort('constant', (800, 0), (400, 0), (40, 120)),
            Cohort('rare', (780, 20), (234, 19), (40, 120)),
            *wine_specs,
            Cohort('quota', bal, (20, 380), (40,), 'quota'),
            Cohort('biased', bal, (100, 300), (120,), 'biased')]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--data', type=Path, default=Path('data/wine-quality.zip'))
    p.add_argument('--pilot', action='store_true')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    specs = all_specs(wine(args.data, args.out))
    fit_wall = time.perf_counter()-start
    r, master = (50, PILOT_SEED) if args.pilot else (R, PRIMARY_SEED)
    jobs = [(c, n) for c in specs for n in c.sizes]
    streams = np.random.SeedSequence(master).spawn(len(jobs))
    meta = []
    for (c, n), seed in zip(jobs, streams, strict=True):
        begin = time.perf_counter()
        ns, xs, residuals = draw(c, n, r, seed)
        intervals, estimate = all_intervals(c.M, ns, xs, residuals)
        assert intervals.shape == (r, len(METHODS), 2) and np.isfinite(intervals).all()
        key = f'{c.name}_{n}'
        np.savez_compressed(args.out/(key+'.npz'), ns=ns, xs=xs, endpoints=intervals,
                            tuned_center=estimate)
        settings = dict(key=key, design=c.design, name=c.name, M=c.M, K=c.K,
                        n=n, index=seed.spawn_key[0], seconds=time.perf_counter()-begin)
        print(json.dumps(settings), flush=True)
        meta.append(settings)
    info = dict(cells=meta, alpha=ALPHA, methods=METHODS, master_seed=master, R=r,
                wine_sha256=WINE_SHA, python=platform.python_version(), fit_seed=FIT_SEED,
                preparation_s=fit_wall, wall_s=time.perf_counter()-start,
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (args.out/'COMPLETE.json').write_text(json.dumps(info, indent=2)+'\n')

if __name__ == '__main__':
    main()
