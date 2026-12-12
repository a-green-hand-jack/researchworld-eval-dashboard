"""E2: finite-sample coverage law. Predictor and scale model fixed per noise family; each rep draws a fresh calibration set of size n,
and the conditional coverage given the calibration set is evaluated on a fixed (very large) test set.
Output: long csv (noise, n, alpha, method, rep, cov)."""
import os, sys, time
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'
import numpy as np, pandas as pd
from cpcomp import *
from run_synth import METHODS
R, NS, ALPHAS = 1000, (20, 50, 100, 500), (0.05, 0.1, 0.2)
NTE = int(sys.argv[2]) if len(sys.argv) > 2 else 5_000_000   # run 1 used 20000 (artefact, see DESIGN.md deviation 5)
meths = [m for m in METHODS if not m[4]]
def one_noise(noise):
    rng = np.random.default_rng(np.random.SeedSequence([20261123, NOISES.index(noise)]))
    W = World(3, 0)
    def draw(n):
        x = draw_x(rng, n, W.p); return x, gen_y(W, x, noise, 1, rng)
    Xtr, Ytr = draw(3000); Xsc, Ysc = draw(2000); Xte, Yte = draw(NTE)
    pred = fit_predictor('ce', Xtr, Ytr, W.V, seed=1)
    Hsc, Hte = pred(Xsc), pred(Xte)
    scl = {}
    out = []
    ncal_tot = sum(NS) * R
    Xc, Yc = draw(ncal_tot); Hc = pred(Xc)
    for name, kind, eps, norm, _ in meths:
        d_te = dist(kind, Hte, Yte, eps); d_c = dist(kind, Hc, Yc, eps)
        if norm:
            if kind not in scl: scl[kind] = fit_scale(np.hstack([Xsc, Hsc]), dist(kind, Hsc, Ysc, eps), seed=0)
            s_te = scl[kind](np.hstack([Xte, Hte])); s_c = scl[kind](np.hstack([Xc, Hc]))
        else:
            s_te, s_c = np.ones(NTE), np.ones(ncal_tot)
        t_sorted = np.sort(d_te / s_te); c_sc = d_c / s_c
        off = 0
        for n in NS:
            for r in range(R):
                s = c_sc[off:off + n]; off += n
                for a in ALPHAS:
                    q = conf_quantile(s, a)
                    cov = 1.0 if np.isinf(q) else np.searchsorted(t_sorted, q, side='right') / NTE
                    out.append((noise, n, a, name, r, cov))
    return out
if __name__ == '__main__':
    # usage: run_e2_beta.py <out.csv> <n_test> <noise>   (one process per noise family; a fork pool deadlocked once)
    res = one_noise(sys.argv[3])
    pd.DataFrame(res, columns=['noise', 'n', 'alpha', 'method', 'rep', 'cov']).to_csv(sys.argv[1], index=False)
