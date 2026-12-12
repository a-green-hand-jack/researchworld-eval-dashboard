"""H5 and the closed-form checks on synthetic matrices with known truth.
Cells: spectrum {one, block, power} x M {30,60,125,500} x SNR {0.5,2,8}; N = 80; k in {1,2,3,5,8,12,20}; greedy A-optimal selection on the *fitted* model.
Per cell and k (averaged over `reps` independent histories, each scored on 400 fresh test rows):
  measured   test MSE over the complement of S, standardisation-free (the truth is already unit-psi scale)
  p_plugin   (sum psi_hat_T + tr(Lam_hat_T' Lam_hat_T P_S))/|T|                 closed form (a) with fitted parameters
  p_bayes    the same closed form with the TRUE parameters at the selected S   (what a perfect model would achieve)
  p_corr     p_plugin + c * psi_bar * r_hat (k + |T| - r_hat) / (M |T|)         finite-history term (d): reduced-rank regression excess risk
  bound      (sum_T psi + sum_{i>k} lambda_i(Lam_T'Lam_T)) / |T|               the sanity floor 3c (true parameters)
Usage: python scripts/20_synthetic.py OUT.parquet [reps]
"""
import os, sys, itertools, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
from fa import FA, greedy_fa
from synth import make_truth, sample

N = 80; KS = [1, 2, 3, 5, 8, 12, 20]; NT = 400
TRUE_R = {'one': 1, 'block': 5, 'power': 10}


def trunc_mse(L, psi, S, T, rho_thr):
    """Closed form (d2 conjecture): the predictor keeps only factors with whitened SNR rho_i > sqrt(N/M) (true directions), the
    rest is treated as noise; exact MSE of that predictor under the TRUE covariance."""
    W = L / np.sqrt(psi)[:, None]
    ev, V = np.linalg.eigh(W.T @ W)
    keep = ev > rho_thr
    C = L @ L.T + np.diag(psi)
    if not keep.any():
        return np.trace(C[np.ix_(T, T)]) / len(T), 0
    Lk = L @ V[:, keep]
    Ls = Lk[S]
    P = np.linalg.inv(np.eye(Lk.shape[1]) + (Ls / psi[S][:, None]).T @ Ls)
    A = Lk[T] @ P @ (Ls / psi[S][:, None]).T
    m = np.trace(C[np.ix_(T, T)]) - 2 * np.trace(A @ C[np.ix_(S, T)]) + np.trace(A @ C[np.ix_(S, S)] @ A.T)
    return m / len(T), int(keep.sum())


def bayes_mse(L, psi, S, T):
    r = L.shape[1]
    Ls = L[S]
    P = np.linalg.inv(np.eye(r) + (Ls / psi[S][:, None]).T @ Ls)
    return (psi[T].sum() + np.einsum('ij,jk,ik->', L[T], P, L[T])) / len(T)


def cell(args):
    kind, M, snr, rep, seed, rank_mode = args
    rng = np.random.default_rng(seed)
    uneq = kind.endswith('_uneq')
    L, psi = make_truth(kind.replace('_uneq', ''), N, snr, rng, psi_spread=10.0 if uneq else 1.0)  # new truth per replicate
    r_true = L.shape[1]
    X = sample(L, psi, M, rng); Xt = sample(L, psi, NT, rng)
    mu = X.mean(0)
    if rank_mode == 'true':
        r = r_true
    else:
        from methods import choose_rank_fa
        r, _ = choose_rank_fa(X - mu, [q for q in (1, 2, 3, 4, 5, 6, 8, 10, 12) if q < M // 3], seed=seed)
    fa = FA(r, psi_floor=0.02).fit(X)
    order = greedy_fa(fa.Lam, fa.psi, max(KS))
    rows = []
    # eigenvalues of the true Lam_T' Lam_T are set-dependent; computed per k
    for k in KS:
        S = order[:k]; T = np.array([j for j in range(N) if j not in S])
        P, V = fa.predict_many(Xt[:, S], S)
        meas = ((P[:, T] - (Xt[:, T] - 0)) ** 2).mean()      # fa.mu includes the training mean estimate
        p_plugin = fa.expected_sq_error(S, T) / len(T)
        p_bayes = bayes_mse(L, psi, S, T)
        ev = np.sort(np.linalg.eigvalsh(L[T].T @ L[T]))[::-1]
        bound = (psi[T].sum() + ev[k:].sum()) / len(T)
        pbar = fa.psi[T].mean()
        corr = pbar * r * (k + len(T) - r) / (M * len(T))
        p_trunc, r_eff = trunc_mse(L, psi, np.array(S), T, np.sqrt(N / M))
        rows.append(dict(kind=kind, M=M, snr=snr, rep=rep, k=k, rank_mode=rank_mode, r_hat=r, rank_eff=r_eff, p_trunc=p_trunc, measured=meas, p_plugin=p_plugin,
                         p_bayes=p_bayes, p_corr=p_plugin + corr, corr=corr, bound=bound))
    return rows


if __name__ == '__main__':
    out = sys.argv[1]; reps = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    modes = sys.argv[3].split(',') if len(sys.argv) > 3 else ['true', 'cv']
    jobs = []
    cells = list(itertools.product(['one', 'block', 'power'], [30, 60, 125, 500], [0.5, 2.0, 8.0])) + \
        list(itertools.product(['one_uneq', 'power_uneq'], [60, 125], [0.5, 2.0, 8.0]))
    for kind, M, snr in cells:
        for rep in range(reps):
            for mode in modes:
                jobs.append((kind, M, snr, rep, zlib.crc32(f'{kind}-{M}-{snr}-{rep}'.encode()) % (1 << 30), mode))
    print('jobs', len(jobs), flush=True)
    res = []
    t0 = time.time()
    with Pool(2) as p:
        for i, r in enumerate(p.imap_unordered(cell, jobs, chunksize=2)):
            res += r
            if i % 100 == 0: print(i, round(time.time() - t0), flush=True)
    pd.DataFrame(res).to_parquet(out)
