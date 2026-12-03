"""E1: main synthetic grid. One task = (cell, rep): draw data, fit predictor + scale models, evaluate all conformal methods.
Usage: python run_synth.py <out.csv> <R> [nproc] [--pilot]"""
import sys, os, time, itertools
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'
import numpy as np, pandas as pd
from cpcomp import *
from scipy.special import gammaln

ALPHA = 0.1
BASE_SEED = 20261122
N_TR, N_SC, N_CAL, N_TE, N_POOL, M_SIZE = 1500, 1000, 500, 2000, 10000, 200
# method = (name, kind, eps, normalised, mondrian)
METHODS = [(k, k, EPS_AIT, False, False) for k in KINDS] + [(k + '-n', k, EPS_AIT, True, False) for k in KINDS] + \
          [('ait4', 'ait', 1e-4, False, False), ('ait2', 'ait', 1e-2, False, False),
           ('euc-m', 'euc', EPS_AIT, False, True), ('ait-m', 'ait', EPS_AIT, False, True)]
_worlds = {}
def get_world(D, ws):
    if (D, ws) not in _worlds: _worlds[(D, ws)] = World(D, ws)
    return _worlds[(D, ws)]

def mondrian_thr(d_cal, g_cal, g_te, alpha):
    thr = np.full(len(g_te), np.inf)
    for g in np.unique(g_cal):
        q = conf_quantile(d_cal[g_cal == g], alpha)
        thr[g_te == g] = q
    return thr   # test groups unseen in calibration keep +inf

def leb_proposals(yh, rng, M=7000):
    """Mixture-of-Dirichlet importance proposals (uniform + Dir(c*yh+0.5), c in 3..1000) for each row of yh."""
    D = yh.shape[1]
    cs = [3, 10, 30, 100, 300, 1000]
    mper = M // (len(cs) + 1)
    P = []
    for i in range(len(yh)):
        alphas = [np.ones(D)] + [c * yh[i] + 0.5 for c in cs]
        ys = np.vstack([rng.dirichlet(a, size=mper) for a in alphas])
        ys = np.maximum(ys, 1e-300); ys /= ys.sum(1, keepdims=True)
        lq = np.stack([dir_logpdf(ys, a) for a in alphas], 0)
        lmix = np.logaddexp.reduce(lq, 0) - np.log(len(alphas))
        P.append((ys, lmix))
    return np.stack([p[0] for p in P]), np.stack([p[1] for p in P])

def leb_fraction(kind, eps, yh, rad, props):
    """IS estimate of lambda(C)/lambda(simplex) for C={y: d(yh,y)<=rad}, one value per row; weights 1/q_mix."""
    ys, lmix = props
    D = yh.shape[1]
    inside = dist(kind, yh[:, None, :], ys, eps) <= rad[:, None]
    w = np.where(inside, np.exp(-lmix), 0.0).sum(1) / ys.shape[1]
    with np.errstate(divide='ignore'):
        return np.where(w > 0, np.exp(gammaln(D)) * w, np.nan)

def run_task(args):
    (D, noise, het, ws, predk), rep, with_leb = args
    t0 = time.time()
    rng = np.random.default_rng(np.random.SeedSequence([BASE_SEED, D, NOISES.index(noise), het, ws, ['ce', 'ilr'].index(predk), rep]))
    W = get_world(D, ws)
    def draw(n):
        x = draw_x(rng, n, W.p); return x, gen_y(W, x, noise, het, rng)
    Xtr, Ytr = draw(N_TR); Xsc, Ysc = draw(N_SC); Xca, Yca = draw(N_CAL); Xte, Yte = draw(N_TE); Xpo, Ypo = draw(N_POOL)
    pred = fit_predictor(predk, Xtr, Ytr, W.V, seed=int(rng.integers(1 << 30)))
    Hsc, Hca, Hte, Hpo = pred(Xsc), pred(Xca), pred(Xte), pred(Xpo[:0])  # Hpo unused
    dirs = rand_dirs(rng, W.p)
    Fsc, Fca, Fte = [np.hstack([a, b]) for a, b in ((Xsc, Hsc), (Xca, Hca), (Xte, Hte))]
    ms = M_SIZE
    cache, scl = {}, {}
    def getd(kind, eps):
        if (kind, eps) not in cache:
            cache[(kind, eps)] = (dist(kind, Hsc, Ysc, eps), dist(kind, Hca, Yca, eps), dist(kind, Hte, Yte, eps),
                                  dist(kind, Hte[:ms, None, :], Ypo[None, :, :], eps))
        return cache[(kind, eps)]
    ymax_te = Hte.max(1)
    g_ca, g_te = Hca.argmax(1), Hte.argmax(1)
    props = leb_proposals(Hte[:100], rng) if with_leb else None
    rows = []
    for name, kind, eps, norm, mond in METHODS:
        d_sc, d_ca, d_te, d_po = getd(kind, eps)
        if norm:
            if kind not in scl: scl[kind] = fit_scale(Fsc, d_sc, seed=ws)
            s_ca, s_te = scl[kind](Fca), scl[kind](Fte)
        else:
            s_ca, s_te = np.ones(N_CAL), np.ones(N_TE)
        if mond:
            thr = mondrian_thr(d_ca / s_ca, g_ca, g_te, ALPHA)
        else:
            thr = np.full(N_TE, conf_quantile(d_ca / s_ca, ALPHA))
        cover = (d_te / s_te) <= thr
        rad = thr * s_te
        inreg = d_po <= rad[:ms, None]
        mass = np.maximum(inreg.mean(1), 0.5 / N_POOL)
        pc = cover.mean()
        null = (rng.uniform(size=N_TE) < pc)
        row = dict(D=D, noise=noise, het=het, world=ws, pred=predk, rep=rep, method=name, cov=pc,
                   wsc=wsc(cover, Xte, dirs), wsc_null=wsc(null, Xte, dirs),
                   log10mass=np.log10(mass).mean(), mass=mass.mean(), inf_frac=np.isinf(thr).mean())
        for i, v in enumerate(strata_cov(cover, Xte[:, 0])): row[f'cov_x1_{i}'] = v
        for i, v in enumerate(strata_cov(cover, ymax_te)): row[f'cov_cf_{i}'] = v
        if with_leb and not mond:
            lf = leb_fraction(kind, eps, Hte[:100], np.minimum(rad[:100], 1e6), props)
            row['log10leb'] = np.nanmean(np.log10(lf)); row['leb_nan'] = np.isnan(lf).mean()
        rows.append(row)
    for r in rows: r['t_task'] = time.time() - t0
    return rows

def cells():
    return [(D, n, h, w, p) for D in (3, 5) for n in NOISES for h in (0, 1) for w in (0, 1, 2) for p in ('ce', 'ilr')]

if __name__ == '__main__':
    out, R = sys.argv[1], int(sys.argv[2])
    nproc = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 30
    pilot = '--pilot' in sys.argv
    cl = cells()
    if pilot: cl = [c for c in cl if c[3] == 0][:4] + [(3, 'dir', 1, 0, 'ce'), (5, 'eucp', 0, 0, 'ilr')]
    tasks = [(c, r, c[0] == 3) for r in range(1000, 1000 + R) for c in cl]
    import multiprocessing as mp
    t0 = time.time(); first = True
    with mp.Pool(nproc) as pool:
        for i, rows in enumerate(pool.imap_unordered(run_task, tasks, chunksize=1)):
            pd.DataFrame(rows).to_csv(out, mode='a', header=not os.path.exists(out), index=False)
            if i % 50 == 0: print(f'{i+1}/{len(tasks)} {time.time()-t0:.0f}s', flush=True)
