"""E4: covariate shift. Train/scale/calibration x ~ U[-1,1]^5; test x has exponential tilt exp(tau*x_1) on x_1.
Compares unweighted split conformal with weighted split conformal using the oracle density ratio exp(tau*x_1)."""
import os, sys, time
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'
import numpy as np, pandas as pd
from cpcomp import *
ALPHA, N_TR, N_SC, N_CAL, N_TE = 0.1, 1500, 1000, 1000, 5000
MS = [('euc', 'euc', False), ('ait', 'ait', False), ('euc-n', 'euc', True), ('ait-n', 'ait', True)]
def run_task(args):
    (noise, het, tau), rep = args
    rng = np.random.default_rng(np.random.SeedSequence([20261126, NOISES.index(noise), het, int(tau * 10), rep]))
    W = World(3, 0)
    def draw(n, t=0.0):
        x = draw_x(rng, n, W.p, t); return x, gen_y(W, x, noise, het, rng)
    Xtr, Ytr = draw(N_TR); Xsc, Ysc = draw(N_SC); Xca, Yca = draw(N_CAL); Xte, Yte = draw(N_TE, tau)
    pred = fit_predictor('ce', Xtr, Ytr, W.V, seed=int(rng.integers(1 << 30)))
    Hsc, Hca, Hte = pred(Xsc), pred(Xca), pred(Xte)
    wca, wte = tilt_weight(Xca, tau), tilt_weight(Xte, tau)
    ess = wca.sum() ** 2 / (wca ** 2).sum()
    rows = []
    for name, kind, norm in MS:
        d_sc, d_ca, d_te = dist(kind, Hsc, Ysc), dist(kind, Hca, Yca), dist(kind, Hte, Yte)
        if norm:
            f = fit_scale(np.hstack([Xsc, Hsc]), d_sc, seed=0)
            s_ca, s_te = f(np.hstack([Xca, Hca])), f(np.hstack([Xte, Hte]))
        else:
            s_ca, s_te = np.ones(N_CAL), np.ones(N_TE)
        sc, st = d_ca / s_ca, d_te / s_te
        q_u = conf_quantile(sc, ALPHA); q_w = weighted_conf_thresholds(sc, wca, wte, ALPHA)
        for scheme, cov in (('unweighted', st <= q_u), ('weighted', st <= q_w)):
            rows.append(dict(noise=noise, het=het, tau=tau, rep=rep, method=name, scheme=scheme, cov=cov.mean(), ess=ess,
                             cov_x1_hi=cov[Xte[:, 0] > 0.5].mean(), cov_x1_lo=cov[Xte[:, 0] < -0.5].mean()))
    return rows
if __name__ == '__main__':
    out, R, nproc = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    tasks = [((n, h, t), r) for r in range(1000, 1000 + R) for n in NOISES for h in (0, 1) for t in (0.0, 1.0, 2.0, 3.0)]
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(nproc) as pool:
        for i, rows in enumerate(pool.imap_unordered(run_task, tasks)):
            pd.DataFrame(rows).to_csv(out, mode='a', header=not os.path.exists(out), index=False)
            if i % 100 == 0: print(i, len(tasks), time.time() - t0, flush=True)
