"""Paired, finite-pool Monte Carlo. Run from the repository root."""
import argparse
import hashlib
import io
import json
import resource
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.special import ndtri
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

import exact

ANALYSIS_SEED = 449221
WINE_SPLIT_SEED = 8271
MODEL_SEED = 8163
ALPHA = .05
METHODS = ['HG', 'Sidak', 'Unres', 'Local', 'BetPPI', 'BetBin', 'PPI', 'PPI++', 'PostWald']
RESULTS = Path('results')
WINE_HASH = '3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4'


def wine():
    path = Path('data/winequality.zip')
    if hashlib.sha256(path.read_bytes()).hexdigest() != WINE_HASH:
        raise ValueError('Wrong UCI archive; see README.md')
    with zipfile.ZipFile(path) as z:
        w, r = [np.loadtxt(io.BytesIO(z.read(f'winequality-{color}.csv')),
                          skiprows=1, delimiter=';') for color in ['white', 'red']]
    X = np.c_[np.r_[w[:, :-1], r[:, :-1]], np.repeat([0, 1], [len(w), len(r)])]
    y = (np.r_[w[:, -1], r[:, -1]] >= 7).astype(np.int8)
    # Keep identical feature vectors in the same split. The split never uses y.
    unique, inv = np.unique(X, axis=0, return_inverse=True)
    tr = np.random.default_rng(WINE_SPLIT_SEED).permutation(len(unique))[:len(unique)//4]
    train = np.isin(inv, tr)
    model = HistGradientBoostingClassifier(max_iter=120, max_leaf_nodes=15,
                                            learning_rate=.07, l2_regularization=1,
                                            early_stopping=False, random_state=MODEL_SEED)
    model.fit(X[train], y[train])
    # No training or recalibration inside the inferential experiment.
    return y[~train], model.predict_proba(X[~train])[:, 1], int(train.sum()), len(unique)


def synthetic(probs, sizes, seed):
    """Draw score jitter and label assignments once, at fixed counts."""
    rng = np.random.default_rng(seed)
    breaks = np.linspace(0, 1, len(sizes)+1)
    y, s = [], []
    for a, b, p, m in zip(breaks[:-1], breaks[1:], probs, sizes):
        k = round(p*m)
        y.extend(rng.permutation(np.repeat([1, 0], [k, m-k])))
        s.extend(rng.uniform(a, b, m))
    return np.array(y), np.array(s)


def top(s, count):
    h = np.zeros(len(s), dtype=bool)
    h[np.argsort(s, kind='stable')[-count:]] = True
    return h


def scenarios():
    y, s = synthetic([.02, .98], [600, 600], 411)
    for n in [40, 160, 600]:
        yield f'Strong-{n}', y, s, s>=.5, n, 0, None
    y, s = synthetic([.20, .80], [600, 600], 412)
    yield 'Moderate', y, s, s>=.5, 160, 1, None
    y, s = synthetic([.50, .50], [600, 600], 413)
    yield 'Flat', y, s, s>=.5, 160, 2, None
    y, s = synthetic([.005, .60], [1140, 60], 414)
    yield 'Rare', y, s, s>=.5, 40, 3, None
    y, s = synthetic([.90, .10, .10, .90], [300]*4, 415)
    yield 'U-median', y, s, s>=.5, 160, 4, None
    yield 'U-tails', y, s, (s<.25)|(s>=.75), 160, 4, None
    y, s, tr, groups = wine()
    for frac, label in [(.5, 'Wine-median'), (.2, 'Wine-top')]:
        yield label, y, s, top(s, int(frac*len(s))), 160, 5, dict(train=tr, groups=groups)


def wald(y, s, hsize, complete_score, x, n0):
    R, n = y.shape
    M = sum(hsize)
    n1 = n-n0
    ym, sm = y.mean(axis=1), s.mean(axis=1)
    yc, sc = y-ym[:, None], s-sm[:, None]
    var = (sc*sc).sum(axis=1)
    b = np.divide((sc*yc).sum(axis=1), var, where=var>0, out=np.zeros(R))
    coefs = np.c_[np.ones(R), b]
    center = ym[:, None]+coefs*(complete_score-sm)[:, None]
    residual = yc[:, :, None]-sc[:, :, None]*coefs[:, None, :]
    se = np.sqrt((1-n/M)*(residual**2).sum(axis=1)/(n*(n-1)))
    # If either stratum has <2 labels, default to label-only FPC Wald.
    w = hsize/M
    counts = np.c_[n0, n1]
    a = x/np.maximum(counts, 1)
    ok = (counts>=2).all(axis=1)
    postmean = np.where(ok, a@w, ym)
    postvar = ((1-counts/hsize)*a*(1-a)/np.maximum(counts-1, 1))@(w**2)
    lvar = (1-n/M)*ym*(1-ym)/(n-1)
    center = np.c_[center, postmean]
    se = np.c_[se, np.sqrt(np.where(ok, postvar, lvar))]
    z = ndtri(1-ALPHA/2)
    bounds = np.stack([center-z*se, center+z*se], axis=-1)
    # All methods may use known completion bounds, including Wald comparators.
    total = x.sum(axis=1)
    return np.clip(bounds, (total/M)[:, None, None], ((total+M-n)/M)[:, None, None])


def experiment(y, s, h, n, seed, R):
    M = len(y)
    rng = np.random.default_rng(np.random.SeedSequence([ANALYSIS_SEED, seed, n]))
    ids = np.stack([rng.choice(M, n, replace=False) for _ in range(R)])
    yy, ss, hh = y[ids], s[ids], h[ids]
    n0 = (~hh).sum(axis=1)
    n1 = n-n0
    x = np.c_[(yy*~hh).sum(axis=1), (yy*hh).sum(axis=1)]
    m = np.array([(~h).sum(), h.sum()])
    a = exact.unstrat(M, n, ALPHA)[x.sum(axis=1)]
    strat_int = np.empty((R, 3, 2), dtype=np.int32)
    for k in np.unique(n0):
        take = n0 == k
        ux, inv = np.unique(x[take], axis=0, return_inverse=True)
        strat_int[take] = exact.strat(*m, k, n-k, ux, ALPHA, min(.005, n**(-.5)))[inv]
    total = x.sum(axis=1)
    def rectifier(sample_score, pool_score):
        b = pool_score + 2*exact.bet(M, (1+yy-sample_score)/2, ALPHA)-1
        return np.clip(b, (total/M)[:, None], ((total+M-n)/M)[:, None])
    bounds = np.concatenate([a[:, None]/M, strat_int[:, [2, 1, 0]]/M,
                             rectifier(ss, s.mean())[:, None],
                             rectifier(hh, h.mean())[:, None],
                             wald(yy, ss, m, s.mean(), x, n0)], axis=1)
    return bounds, n0, n1, x


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reps', type=int, default=10000)
    p.add_argument('--only', nargs='*', help='optional subset of scenario identifiers')
    p.add_argument('--out', type=Path, default=RESULTS)
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    meta = []
    for name, y, s, h, n, seed, extra in scenarios():
        if args.only is not None and name not in args.only:
            continue
        start, cpu = time.perf_counter(), time.process_time()
        bounds, n0, n1, x = experiment(y, s, h, n, seed, args.reps)
        t = [int(y[~h].sum()), int(y[h].sum())]
        m = [int((~h).sum()), int(h.sum())]
        truth = y.mean()
        np.savez_compressed(args.out/f'{name}.npz', bounds=bounds, methods=METHODS, n0=n0, n1=n1, x=x,
                            y=y, s=s, h=h)
        row = dict(name=name, M=len(y), n=n, R=args.reps, m=m, T=t, truth=truth,
                   auc=roc_auc_score(y,s), score_correlation=np.corrcoef(y,s)[0,1],
                   cutoff_score=float(s[h].min()) if extra else None,
                   empty=int(((n0==0)|(n1==0)).sum()),
                   seconds=round(time.perf_counter()-start,2), cpu_seconds=round(time.process_time()-cpu,2),
                   max_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1), **(extra or {}))
        meta.append(row)
        hit = ((bounds[:,:,0]<=truth) & (truth<=bounds[:,:,1])).mean(axis=0)
        width = np.diff(bounds, axis=-1).mean(axis=0).ravel()
        print(name, row, '\n ', dict(zip(METHODS,zip(np.round(hit,4), np.round(width,4)))), flush=True)
    (args.out/'metadata.json').write_text(json.dumps(meta, indent=2)+'\n')


if __name__ == '__main__':
    main()
