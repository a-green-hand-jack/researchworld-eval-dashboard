"""Fixed synthetic simplex experiment. Run with python -m src.run."""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.special import betaincinv, ndtri
from scipy.stats import qmc, binom, beta

POP = ('D-int', 'D-edge', 'L-int', 'L-edge', 'L-equal')
SCORES = ('TV', 'Hellinger', 'Aitchison', 'Area oracle')
CAL = ('pooled', 'stratified')
N = (100, 1000)
REF = ('uniform', 'logratio')
P = (0.9, 0.1)
B = np.array([[1/np.sqrt(2), -1/np.sqrt(2), 0],
              [1/np.sqrt(6), 1/np.sqrt(6), -2/np.sqrt(6)]])
CENTERS = (np.full(3, 1/3), np.array([.72, .27, .01]))
STRIPS = (np.array([0., 1.]), np.array([0., .002, .01, .035, .10, 1.]))
CDF_POWER, AREA_POWER, LOG_POWER = 12, 11, 12


def rng(seed, pop, rep, stream):
    return np.random.default_rng(np.random.SeedSequence([seed, pop, rep, stream]))


def sobol(seed, pop, rep, stream, power):
    u = qmc.Sobol(2, scramble=True, bits=52, rng=rng(seed, pop, rep, stream)).random_base2(power)
    return np.maximum(u, np.finfo(float).eps)


def center(pop):
    return CENTERS[int(pop in (1, 3, 4))]


def sigma(pop, g):
    return .15 if g == 0 or pop == 4 else .45


def alpha(pop, g):
    return (150 if g == 0 else 20) * center(pop)


def logistic(z, p):
    l = z @ B + np.log(p)
    w = np.exp(l - np.max(l, axis=-1, keepdims=True))
    return w / w.sum(axis=-1, keepdims=True)


def eval_draw(pop, g, u):
    if pop >= 2:
        return logistic(ndtri(u) * sigma(pop, g), center(pop))
    a, b, c = alpha(pop, g)
    y3 = betaincinv(c, a+b, u[:, 0])
    v = betaincinv(b, a, u[:, 1])
    return np.column_stack(((1-y3)*(1-v), (1-y3)*v, y3))


def calibration(seed, pop, rep):
    r = rng(seed, pop, rep, 0)
    g = (r.random(max(N)) < P[1]).astype(int)
    y = np.empty((len(g), 3))
    for j in range(2):
        ids = g == j
        if pop < 2:
            y[ids] = r.dirichlet(alpha(pop, j), size=ids.sum())
        else:
            y[ids] = logistic(r.normal(size=(ids.sum(), 2)) * sigma(pop, j), center(pop))
    return g, y


def distances(y, p):
    if not np.all(y > 0):
        raise ValueError('Synthetic study intended positive compositions only')
    ly = np.log(y)
    lr = ly - np.log(p)
    ac = np.linalg.norm(lr - lr.mean(axis=1, keepdims=True), axis=1)
    return np.column_stack((.5 * np.abs(y-p).sum(axis=1),
                            np.linalg.norm(np.sqrt(y)-np.sqrt(p), axis=1)/np.sqrt(2), ac)), ly


def scores(y, pop, g):
    d, ly = distances(y, center(pop))
    oracle = (np.sum(-(alpha(pop, g)-1)*ly, axis=1) if pop < 2 else
              d[:, 2]**2/(2*sigma(pop, g)**2) + ly.sum(axis=1))
    return np.column_stack((d, oracle)).T


def uniform_strip(u, lo, hi):
    # Stable inversion for truncated marginal Beta(1,2).
    mass = (hi-lo)*(2-lo-hi)
    v = lo*(2-lo) + mass*u[:, 0]
    y3 = v/(1+np.sqrt(1-v))
    return np.column_stack(((1-y3)*(1-u[:, 1]), (1-y3)*u[:, 1], y3)), mass


def rank(n):
    return (9*(n+1)+9)//10


def radii(x):
    n = x.shape[-1]
    k = rank(n)
    return np.partition(x, k-1, axis=-1)[..., k-1] if k <= n else np.full(x.shape[:-1], np.inf)


def content(sorted_scores, r):
    """Shapes (score, grid) and (..., score); inclusive sublevel sets."""
    return np.stack([np.searchsorted(s, r[..., j], side='right')
                     for j,s in enumerate(sorted_scores)], axis=-1) / sorted_scores.shape[-1]


def exact_group(n, prevalence, tail=.85):
    b = np.arange(n+1)
    k = rank(b)
    w = binom.pmf(b, n, prevalence)
    f = k > b
    return np.array([w @ (k/(b+1)), w[~f] @ beta.cdf(tail, k[~f], b[~f]+1-k[~f]), w[f].sum()])


def evaluate(seed, pop, rep, step, q, coarse=None):
    # q[n, calibration method, group, candidate score]; matched[group, score].
    p = center(pop)
    qs, matched, c_at_coarse = [], [], []
    coverage = np.empty_like(q)
    for g in range(2):
        u = sobol(seed, pop, rep, 10+g, CDF_POWER+step)
        cdf = np.sort(scores(eval_draw(pop, g, u), pop, g), axis=1)
        coverage[:, :, g, :] = content(cdf[:3], q[:, :, g, :])
        m = len(u)
        matched.append(cdf[:, (9*m+9)//10-1])
        if coarse is not None:
            c_at_coarse.append(content(cdf, coarse[g]))
    qs = np.asarray(matched)
    size = np.zeros(q.shape + (2,))
    msize = np.zeros(qs.shape + (2,))
    strips = STRIPS[int(pop in (1, 3, 4))]
    for j, (lo, hi) in enumerate(zip(strips[:-1], strips[1:])):
        u = sobol(seed, pop, rep, 20+j, AREA_POWER+step)
        y, w = uniform_strip(u, lo, hi)
        for g in range(2):
            grid = np.sort(scores(y, pop, g), axis=1)
            size[:, :, g, :, 0] += w*content(grid[:3], q[:, :, g, :])
            msize[g, :, 0] += w*content(grid, qs[g])
    y = logistic(ndtri(sobol(seed, pop, rep, 30, LOG_POWER+step)) * .9, p)
    for g in range(2):
        grid = np.sort(scores(y, pop, g), axis=1)
        size[:, :, g, :, 1] = content(grid[:3], q[:, :, g, :])
        msize[g, :, 1] = content(grid, qs[g])
    return coverage, size, qs, msize, np.asarray(c_at_coarse)


def one(seed, pop, rep, audit):
    groups, y = calibration(seed, pop, rep)
    s = distances(y, center(pop))[0].T
    counts = np.zeros((len(N), 2), dtype=int)
    q = np.empty((len(N), 2, 2, 3))
    for i,n in enumerate(N):
        q[i, 0] = radii(s[:, :n])
        for g in range(2):
            ids = groups[:n] == g
            counts[i, g] = ids.sum()
            q[i, 1, g] = radii(s[:, :n][:, ids])
    cov, size, mq, ms, _ = evaluate(seed, pop, rep, 0, q)
    out = dict(counts=counts, q=q, coverage=cov, set_mass=size, matched_q=mq, matched_mass=ms)
    if audit:
        ac, av, ar, am, cc = evaluate(seed, pop, rep, 2, q, mq)
        out.update(audit_coverage=ac, audit_set_mass=av, audit_matched_q=ar,
                   audit_matched_mass=am, audit_content_at_coarse=cc)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--seed', type=int, default=971381)
    ap.add_argument('--reps', type=int, default=256)
    ap.add_argument('--audit', type=int, default=32)
    a = ap.parse_args()
    if not 0 <= a.audit <= a.reps or a.reps < 2:
        ap.error('need 0 <= audit <= reps and reps >= 2')
    a.out.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    records = {}
    for i,name in enumerate(POP):
        rs = {}
        for r in range(a.reps):
            for k,v in one(a.seed, i, r, r < a.audit).items():
                rs.setdefault(k, []).append(v)
        for k,v in rs.items():
            records.setdefault(k, []).append(v)
        print(f'{name}: {a.reps} complete; {time.perf_counter()-start:.2f} s elapsed', flush=True)
    cases = a.out/'cases.npz'
    np.savez_compressed(cases, **{k:np.asarray(v) for k,v in records.items()})
    m = dict(seed=a.seed, reps=a.reps, audit=a.audit, populations=POP, n=N, calibration=CAL,
             scores=SCORES, refs=REF, prevalence=P, powers=[CDF_POWER, AREA_POWER, LOG_POWER],
             wall_s=time.perf_counter()-start, process_cpu_s=time.process_time()-cpu,
             numpy=np.__version__, scipy=scipy.__version__, python=platform.python_version(),
             platform=platform.platform(), cases_sha256=hashlib.sha256(cases.read_bytes()).hexdigest())
    (a.out/'COMPLETE.json').write_text(json.dumps(m, indent=2)+'\n')


if __name__ == '__main__':
    main()
