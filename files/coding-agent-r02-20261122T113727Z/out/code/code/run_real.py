"""E7: CIFAR-10H. yhat = softmax of a CNN trained on CIFAR-10 train; y = human vote distribution (CIFAR-10H) for the 10k CIFAR-10 test images.
Reps = random splits of the 10k images into scale / calibration / test. The CNN is fixed (one training run)."""
import os, sys, time
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[_v] = '1'
import numpy as np, pandas as pd
from cpcomp import *
from run_synth import METHODS, mondrian_thr
ALPHA, N_SC, N_CAL, M_SIZE = 0.1, 2000, 1000, 1000
def load(cnn, h10):
    P = np.load(cnn)['probs']; Hh = np.load(h10)
    P = np.maximum(P, 1e-12); P /= P.sum(1, keepdims=True)
    return P, Hh
def run_split(args):
    (P, Hh), rep, alpha = args
    n = len(P); rng = np.random.default_rng(np.random.SeedSequence([20261128, rep]))
    perm = rng.permutation(n); isc, ica, ite = perm[:N_SC], perm[N_SC:N_SC + N_CAL], perm[N_SC + N_CAL:]
    ent = -(P * np.log(P)).sum(1, keepdims=True)
    F = np.hstack([P, ent])
    dirs = rand_dirs(rng, P.shape[1])
    Psc, Pca, Pte = P[isc], P[ica], P[ite]; Ysc, Yca, Yte = Hh[isc], Hh[ica], Hh[ite]
    ms = M_SIZE; cache, scl = {}, {}
    def getd(kind, eps):
        if (kind, eps) not in cache:
            cache[(kind, eps)] = (dist(kind, Psc, Ysc, eps), dist(kind, Pca, Yca, eps), dist(kind, Pte, Yte, eps),
                                  dist(kind, Pte[:ms, None, :], Ysc[None, :, :], eps))
        return cache[(kind, eps)]
    g_ca, g_te = Pca.argmax(1), Pte.argmax(1)
    key_ent, key_max = ent[ite, 0], Pte.max(1)
    rows = []
    for name, kind, eps, norm, mond in METHODS:
        d_sc, d_ca, d_te, d_po = getd(kind, eps)
        if norm:
            if kind not in scl: scl[kind] = fit_scale(F[isc], d_sc, seed=0)
            s_ca, s_te = scl[kind](F[ica]), scl[kind](F[ite])
        else:
            s_ca, s_te = np.ones(N_CAL), np.ones(len(ite))
        thr = mondrian_thr(d_ca / s_ca, g_ca, g_te, alpha) if mond else np.full(len(ite), conf_quantile(d_ca / s_ca, alpha))
        cover = (d_te / s_te) <= thr
        mass = np.maximum((d_po <= (thr * s_te)[:ms, None]).mean(1), 0.5 / N_SC)
        pc = cover.mean()
        null = rng.uniform(size=len(ite)) < pc
        row = dict(alpha=alpha, rep=rep, method=name, cov=pc, wsc=wsc(cover, Pte, dirs), wsc_null=wsc(null, Pte, dirs),
                   log10mass=np.log10(mass).mean(), mass=mass.mean(), inf_frac=np.isinf(thr).mean(), thr_med=float(np.median((thr * s_te)[np.isfinite(thr)])) if np.isfinite(thr).any() else np.nan, floor_frac=(mass <= 0.5 / N_SC + 1e-12).mean())
        for i, v in enumerate(strata_rank(cover, key_max)): row[f'cov_cf_{i}'] = v
        for i, v in enumerate(strata_rank(cover, key_ent)): row[f'cov_ent_{i}'] = v
        cc = [cover[g_te == c].mean() for c in range(P.shape[1]) if (g_te == c).sum() >= 30]
        row['cov_class_min'] = min(cc); row['cov_class_max'] = max(cc)
        rows.append(row)
    return rows
if __name__ == '__main__':
    cnn, h10, out, R, nproc = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    data = load(cnn, h10)
    tasks = [(data, r, a) for a in (0.1, 0.2, 0.05) for r in range(R if a == 0.1 else R // 5)]
    import multiprocessing as mp
    with mp.Pool(nproc) as pool:
        res = pool.map(run_split, tasks, chunksize=2)
    pd.DataFrame([r for rr in res for r in rr]).to_csv(out, index=False)
