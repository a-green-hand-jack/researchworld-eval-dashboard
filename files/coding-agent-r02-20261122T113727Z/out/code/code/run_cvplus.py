"""E5: split conformal vs CV+ (K=5) at small total sample size n_tot (D=3, world 0, homoscedastic, scores euc/ait)."""
import os, sys, time
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'
import numpy as np, pandas as pd
from cpcomp import *
ALPHA, K, N_TE, N_POOL, MS_ = 0.1, 5, 2000, 5000, 200
def run_task(args):
    (noise, ntot), rep = args
    rng = np.random.default_rng(np.random.SeedSequence([20261127, NOISES.index(noise), ntot, rep]))
    W = World(3, 0)
    def draw(n):
        x = draw_x(rng, n, W.p); return x, gen_y(W, x, noise, 0, rng)
    X, Y = draw(ntot); Xte, Yte = draw(N_TE); Xpo, Ypo = draw(N_POOL)
    rows = []
    # split: half train, half calibration
    h = ntot // 2
    pr = fit_predictor('ce', X[:h], Y[:h], W.V, seed=int(rng.integers(1 << 30)))
    Hc, Ht = pr(X[h:]), pr(Xte)
    Hp = pr(Xte[:MS_])
    # CV+: fold models
    folds = np.arange(ntot) % K; rng.shuffle(folds)
    prs = [fit_predictor('ce', X[folds != k], Y[folds != k], W.V, seed=int(rng.integers(1 << 30))) for k in range(K)]
    Hk_te = [p(Xte) for p in prs]
    Hk_tr = [prs[folds[i]](X[i:i + 1])[0] for i in range(ntot)]   # out-of-fold prediction for training point i
    Hk_tr = np.array(Hk_tr)
    kneed = int(np.ceil((1 - ALPHA) * (ntot + 1)))
    for kind in ('euc', 'ait'):
        # split
        s = dist(kind, Hc, Y[h:]); q = conf_quantile(s, ALPHA)
        cov = (dist(kind, Ht, Yte) <= q)
        mass = (dist(kind, Hp[:, None, :], Ypo[None]) <= q).mean(1)
        rows.append(dict(noise=noise, ntot=ntot, rep=rep, scheme='split', score=kind, cov=cov.mean(), log10mass=np.log10(np.maximum(mass, 0.5 / N_POOL)).mean()))
        # CV+
        R_i = dist(kind, Hk_tr, Y)
        Rk = [np.sort(R_i[folds == k]) for k in range(K)]
        cnt = np.zeros(N_TE, dtype=int)
        for k in range(K): cnt += np.searchsorted(Rk[k], dist(kind, Hk_te[k], Yte), side='left')
        cov = cnt < kneed
        cntp = np.zeros((MS_, N_POOL), dtype=int)
        for k in range(K): cntp += np.searchsorted(Rk[k], dist(kind, Hk_te[k][:MS_, None, :], Ypo[None]), side='left')
        mass = (cntp < kneed).mean(1)
        rows.append(dict(noise=noise, ntot=ntot, rep=rep, scheme='cv+', score=kind, cov=cov.mean(), log10mass=np.log10(np.maximum(mass, 0.5 / N_POOL)).mean()))
    return rows
if __name__ == '__main__':
    out, R, nproc = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    tasks = [((n, nt), r) for r in range(1000, 1000 + R) for n in ('ln', 'dir') for nt in (60, 150, 400)]
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(nproc) as pool:
        for i, rows in enumerate(pool.imap_unordered(run_task, tasks)):
            pd.DataFrame(rows).to_csv(out, mode='a', header=not os.path.exists(out), index=False)
            if i % 100 == 0: print(i, len(tasks), time.time() - t0, flush=True)
