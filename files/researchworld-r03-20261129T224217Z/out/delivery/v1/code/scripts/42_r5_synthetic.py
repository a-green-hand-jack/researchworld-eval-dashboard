"""H5' (idea-repo method_and_theory.md section 6.2): the synthetic H5 grid with a fresh seed family ('r5-' prefix), adding the
spike-inversion forecast p_spike (src/r5.py spike_forecast: computed from the data and the fitted noise only, no true parameters).
Same cells, k grid, rank modes and measurement as scripts/20_synthetic.py (plug-in, finite-history, truncation and true-parameter predictions kept).
python scripts/42_r5_synthetic.py OUT.parquet [reps]
"""
import os, sys, itertools, time, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
from fa import FA, greedy_fa
from synth import make_truth, sample
import r5

N = 80; KS = [1, 2, 3, 5, 8, 12, 20]; NT = 400


def bayes_mse(L, psi, S, T):
    Ls = L[S]
    P = np.linalg.inv(np.eye(L.shape[1]) + (Ls / psi[S][:, None]).T @ Ls)
    return (psi[T].sum() + np.einsum('ij,jk,ik->', L[T], P, L[T])) / len(T)


def cell(args):
    kind, M, snr, rep, seed, rank_mode = args
    rng = np.random.default_rng(seed)
    uneq = kind.endswith('_uneq')
    L, psi = make_truth(kind.replace('_uneq', ''), N, snr, rng, psi_spread=10.0 if uneq else 1.0)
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
    for k in KS:
        S = order[:k]; T = np.array([j for j in range(N) if j not in S])
        P, V = fa.predict_many(Xt[:, S], S)
        meas = ((P[:, T] - Xt[:, T]) ** 2).mean()
        p_spike, q = r5.spike_forecast(X, fa.psi, np.array(S), T)
        p_plugin = fa.expected_sq_error(S, T) / len(T)
        rows.append(dict(kind=kind, M=M, snr=snr, rep=rep, k=k, rank_mode=rank_mode, r_hat=r, rank_eff_spike=q, measured=meas,
                         p_plugin=p_plugin, p_bayes=bayes_mse(L, psi, S, T), p_spike=p_spike))
    return rows


if __name__ == '__main__':
    out = sys.argv[1]; reps = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    cells = list(itertools.product(['one', 'block', 'power'], [30, 60, 125, 500], [0.5, 2.0, 8.0])) + \
        list(itertools.product(['one_uneq', 'power_uneq'], [60, 125], [0.5, 2.0, 8.0]))
    jobs = [(kind, M, snr, rep, zlib.crc32(f'r5-{kind}-{M}-{snr}-{rep}'.encode()) % (1 << 30), mode)
            for kind, M, snr in cells for rep in range(reps) for mode in ('true', 'cv')]
    print('jobs', len(jobs), flush=True)
    res = []; t0 = time.time()
    with Pool(2) as p:
        for i, r_ in enumerate(p.imap_unordered(cell, jobs, chunksize=2)):
            res += r_
            if i % 100 == 0: print(i, round(time.time() - t0), flush=True)
    pd.DataFrame(res).to_parquet(out)
