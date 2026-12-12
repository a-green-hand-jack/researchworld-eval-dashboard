"""Independent split-conformal trials for observed simplex responses."""
import argparse
import csv
import json
import platform
import resource
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import helmert
from scipy.special import gammaln, softmax
from scipy.stats import qmc

ROOT = Path(__file__).resolve().parents[1]
SEED = 430728
ALPHA = 0.10
PG = 0.20
SHIFT_PG = 0.60
WEIGHTS = (0.05, 0.20, 0.50)
FIT_N = 2000
TEST_N = 4000
REPS = 160
QMC_POWER = 15
CHECK_REPS = 24
SCENARIOS = {
    # K, high-group scale multiplier, structural zeros, calibration n
    'H3': (3, 1.0, False, 499),
    'D3': (3, 2.8, False, 499),
    'D6': (6, 2.8, False, 499),
    'B3': (3, 2.8, True, 499),
    'B6': (6, 2.8, True, 499),
    'S3': (3, 2.8, False, 49),
    'M3': (3, 2.8, False, 499),  # exploratory covariance-preserving contamination
}


def parms(k, face):
    d = k - 1
    # Deterministic rotated, anisotropic covariance, different for each dimension.
    rng = np.random.default_rng(np.random.SeedSequence([SEED, 9, k, int(face)]))
    rot = np.linalg.qr(rng.normal(size=(d, d)))[0]
    std = (0.72 if face else 0.65) * np.geomspace(1., 0.16, d)
    j = np.arange(d)
    beta = np.array([0.30 * np.cos(j + 0.3), 0.85 * np.cos(0.9 * j),
                     0.87 * np.sin(j + 0.65), 0.55 * np.cos(j + 0.5)])
    return rot * std, beta


def design(t):
    return np.column_stack((np.ones_like(t), t))


def sample(rng, n, k, scale, boundary, contaminate=False):
    g = (rng.random(n) < PG).astype(int)
    t = rng.uniform(-1, 1, n)
    b = rng.random(n) < np.where(g == 1, .36, .06) if boundary else np.zeros(n, bool)
    y = np.zeros((n, k))
    pivots = np.zeros(n)
    for is_face in (False, True) if boundary else (False,):
        idx = (b == is_face)
        kk = k - int(is_face)
        axes, beta = parms(kk, is_face)
        x = design(t[idx])
        group = g[idx, None]
        latent_noise = rng.normal(size=(len(x), kk - 1))
        if contaminate:
            wide = rng.random(len(x)) < .22
            multiplier = np.where(wide, np.sqrt((1-.78*.30**2)/.22), .30)
            latent_noise *= np.where(group, multiplier[:, None], 1.)
        mu = x @ beta[:2] + group * (x @ beta[2:])
        z = mu + (latent_noise @ axes.T) * np.where(group, scale, 1.)
        y[idx, :kk] = softmax(z @ helmert(kk), axis=1)
        pivots[idx] = np.linalg.norm(latent_noise, axis=1)
    return g, t, b, y, pivots


def gauss_fit(x, z):
    coef = np.linalg.lstsq(x, z, rcond=None)[0]
    e = z - x @ coef
    cov = (e.T @ e) / len(e) + 1e-5 * np.eye(e.shape[1])
    chol = np.linalg.cholesky(cov)
    return coef, np.linalg.inv(chol).T, -np.log(chol.diagonal()).sum()


def ilr(y):
    return np.log(y) @ helmert(y.shape[1]).T


def clipped(y, eps):
    return ilr((y + eps) / (1 + y.shape[1] * eps))


def fit(data, boundary):
    g, t, b, y, _ = data
    models = []
    for i in (0, 1):
        x, w, face = design(t[g == i]), y[g == i], b[g == i]
        raw = np.linalg.lstsq(x, w, rcond=None)[0]
        mae = np.maximum(np.abs(w - raw_center(x, raw)).mean(axis=0), 1e-5)
        m = dict(raw=raw, mae=mae)
        m['interior'] = gauss_fit(x[~face], ilr(w[~face]))
        if boundary:
            # Low-probability empty/singleton training face guard, never used in the full run.
            kk = w.shape[1] - 1
            m['face_n'] = int(face.sum())
            m['face'] = (gauss_fit(x[face], ilr(w[face, :kk])) if face.sum() >= 2
                         else (np.zeros((2, kk - 1)), np.eye(kk - 1), 0.))
            m['face_prob'] = (face.sum() + 0.5) / (len(w) + 1)
            for eps in (1e-4, 1e-2):
                m[eps] = gauss_fit(x, clipped(w, eps))
        models.append(m)
    return models


def raw_center(x, coef):
    center = np.maximum(x @ coef, 0.)
    return center / center.sum(axis=1, keepdims=True)


def gauss_eval(x, z, model):
    coef, whitening, log_norm = model
    e = z - x @ coef
    return np.linalg.norm(e, axis=1), np.linalg.norm(e @ whitening, axis=1), log_norm


def evaluate_scores(t, face, y, m, boundary):
    x = design(t)
    abs_error = np.abs(y - raw_center(x, m['raw']))
    out = {'l2': np.linalg.norm(abs_error, axis=1),
           'box': (abs_error / m['mae']).max(axis=1), 'coord': abs_error}
    out['ilr'] = np.full(len(y), np.inf)
    out['iso'] = np.full(len(y), np.inf)
    log_density = np.empty(len(y))
    for f in (False, True) if boundary else (False,):
        idx = (face == f)
        yy = y[idx, :y.shape[1] - int(f)]
        k = yy.shape[1]
        r0, r1, c = gauss_eval(x[idx], ilr(yy), m['face' if f else 'interior'])
        if not f:
            out['iso'][idx] = r0
            out['ilr'][idx] = r1
        log_density[idx] = (c - 0.5 * (r1**2 + (k - 1) * np.log(2 * np.pi))
                            - 0.5 * np.log(k) - gammaln(k) - np.log(yy).sum(axis=1))
    if boundary:
        for eps, method in [(1e-4, 'clip'), (1e-2, 'clip2')]:
            out[method] = gauss_eval(x, clipped(y, eps), m[eps])[1]
        p = np.where(face, m['face_prob'], 1 - m['face_prob'])
        for w, method in zip(WEIGHTS, ('den05', 'den', 'den50')):
            out[method] = -log_density - np.log(p / np.where(face, w, 1 - w))
    else:
        out['den'] = -log_density
    return out


def order_quantile(values):
    n = len(values)
    # Exact integer ceiling for nominal 9/10; no interpolation.
    r = (9 * (n + 1) + 9) // 10
    if r > n:
        return np.full(values.shape[1:], np.inf)
    return np.partition(values, r - 1, axis=0)[r - 1]


def pass_set(values, q):
    membership = values <= q
    return membership if membership.ndim == 1 else membership.all(axis=1)


def integration_scores(rng, power, k, face, m, boundary):
    kk = k - int(face)
    u = qmc.Sobol(d=kk, scramble=True, rng=rng).random_base2(power)
    t = 2 * u[:, 0] - 1
    # Sorted-uniform spacings have law Dirichlet(1,...,1).
    cuts = np.column_stack((np.zeros(len(t)), np.sort(u[:, 1:], axis=1), np.ones(len(t))))
    y = np.diff(cuts, axis=1)
    # Guard digital ties in the finite-bit net; theoretical reference has no ties.
    zero = (y <= 0).any(axis=1)
    if zero.any():
        y[zero] = rng.dirichlet(np.ones(kk), zero.sum())
    if face:
        y = np.column_stack((y, np.zeros(len(t))))
    return evaluate_scores(t, np.full(len(t), face), y, m, boundary)


def one_trial(name, rep, power, do_checks):
    k, scale, boundary, nc = SCENARIOS[name]
    trial = np.random.SeedSequence([SEED, list(SCENARIOS).index(name), rep])
    rng = [np.random.default_rng(s) for s in trial.spawn(11)]
    m = fit(sample(rng[0], FIT_N, k, scale, boundary, name == 'M3'), boundary)
    cal = sample(rng[1], nc, k, scale, boundary, name == 'M3')
    test = sample(rng[2], TEST_N, k, scale, boundary, name == 'M3')
    cs, ts, probes, checks = [], [], {}, {}
    cb = [cal[2][cal[0] == g] for g in (0, 1)]
    tb = [test[2][test[0] == g] for g in (0, 1)]
    for g in (0, 1):
        go = cal[0] == g
        cs.append(evaluate_scores(cal[1][go], cal[2][go], cal[3][go], m[g], boundary))
        go = test[0] == g
        ts.append(evaluate_scores(test[1][go], test[2][go], test[3][go], m[g], boundary))
        for b in range(1 + int(boundary)):
            probes[g, b] = integration_scores(rng[3 + 2*g + b], power, k, b, m[g], boundary)
            if do_checks:
                checks[g, b] = integration_scores(rng[7 + 2*g + b], power + 1, k, b, m[g], boundary)

    rows = []
    for method in cs[0]:
        pooled = np.concatenate([s[method] for s in cs])
        modes = ['pool']
        if method != 'coord':
            modes.append('group')
        if boundary and method in ('l2', 'clip', 'den'):
            modes.append('groupface')
        for mode in modes:
            levels = range(1 + int(boundary))
            if mode == 'pool':
                q = order_quantile(pooled)
                qs = [{b:q for b in levels} for _ in (0,1)]
            elif mode == 'group':
                qs = [{b:order_quantile(s[method]) for b in levels} for s in cs]
            else:
                qs = [{b:order_quantile(cs[g][method][cb[g] == b]) for b in levels} for g in (0,1)]
            if mode == 'groupface':
                hit = [np.empty(len(tb[g]), dtype=bool) for g in (0,1)]
                for g in (0,1):
                    for b in levels:
                        sel = tb[g] == b
                        hit[g][sel] = pass_set(ts[g][method][sel], qs[g][b])
            else:
                hit = [pass_set(ts[g][method], qs[g][0]) for g in (0,1)]
            c0, c1 = (hits.mean() for hits in hit)
            c = np.concatenate(hit).mean()  # iid test mean, not group reweighting
            v = [(1-PG)*pass_set(probes[0, b][method], qs[0][b]).mean() +
                 PG*pass_set(probes[1, b][method], qs[1][b]).mean() for b in levels]
            v2 = [(1-PG)*pass_set(checks[0, b][method], qs[0][b]).mean() +
                  PG*pass_set(checks[1, b][method], qs[1][b]).mean() for b in levels
                  ] if do_checks else [np.nan]*len(v)
            if boundary:
                b = np.concatenate(tb)
                a = np.concatenate(hit)
                cb0, cb1 = a[~b].mean(), a[b].mean()
                face_full = [int(np.isposinf(qs[g][1]).all()) for g in (0,1)]
                face_hit = [hit[g][tb[g]].mean() for g in (0,1)]
            else:
                v.append(np.nan)
                v2.append(np.nan)
                cb0, cb1 = c, np.nan
                face_full = [np.nan, np.nan]
                face_hit = [np.nan, np.nan]
            # For the naive marginal diagnostic record its mean component-wise coverage too.
            coordcov = (np.concatenate([ts[g]['coord'] <= qs[g][0] for g in (0,1)]).mean()
                        if method == 'coord' else np.nan)
            rows.append(dict(scenario=name, rep=rep, method=method, mode=mode,
                             coverage=c, low=c0, high=c1, shifted=(1-SHIFT_PG)*c0+SHIFT_PG*c1,
                             interior=cb0, face=cb1, size0=v[0], size1=v[1],
                             check0=v2[0], check1=v2[1], gap=c0-c1, coordcov=coordcov,
                             full0=int(all(np.isposinf(q).all() for q in qs[0].values())),
                             full1=int(all(np.isposinf(q).all() for q in qs[1].values())),
                             cal1=int((cal[0] == 1).sum()),
                             face_fit_min=min(mm.get('face_n', -1) for mm in m),
                             face_full0=face_full[0],face_full1=face_full[1],
                             face_hit0=face_hit[0],face_hit1=face_hit[1]))
    if name == 'D3':
        q = order_quantile(cal[4])
        rows.append(dict(scenario=name, rep=rep, method='pivot', mode='pool',
                         coverage=(test[4] <= q).mean(), low=np.nan, high=np.nan, shifted=np.nan,
                         interior=np.nan, face=np.nan, size0=np.nan, size1=np.nan,
                         check0=np.nan, check1=np.nan, gap=np.nan, full0=0, full1=0, cal1=-1,
                         face_fit_min=-1, coordcov=np.nan, face_full0=np.nan,face_full1=np.nan,
                         face_hit0=np.nan,face_hit1=np.nan))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reps', type=int, default=REPS)
    p.add_argument('--power', type=int, default=QMC_POWER)
    p.add_argument('--out', type=Path, default=ROOT / 'results')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    data = []
    for name in SCENARIOS:
        tick = time.perf_counter()
        for rep in range(args.reps):
            data.extend(one_trial(name, rep, args.power, rep < CHECK_REPS))
        print(f'{name} completed in {time.perf_counter()-tick:.2f} seconds', flush=True)
    with (args.out / 'trials.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    meta = dict(seed=SEED, reps=args.reps, alpha=ALPHA, scenarios=SCENARIOS, qmc_power=args.power,
                fit=FIT_N, test=TEST_N, check_reps=min(args.reps, CHECK_REPS), numpy=np.__version__,
                scipy=scipy.__version__, python=platform.python_version(), seconds=time.perf_counter()-start,
                peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    (args.out / 'run.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(f"total elapsed time: {meta['seconds']:.2f} seconds", flush=True)


if __name__ == '__main__':
    main()
