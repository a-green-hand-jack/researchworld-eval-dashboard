"""H5' (post-hoc): score the d3 finite-M forecast  naive(S) * exp((a + b q_k)/(M - e)),  a=5.3 b=3.2 e=-1.7 FIXED (constants given by the idea role,
never refitted here), on FRESH seeds, beside the first-version forecasts (oracle, naive, fm).  Grid 1: the E1 grid (one/block/power x h x M, N=48);
grid 2: other spectra (power 0.8 / 2.5, unequal blocks); grid 3: other N (24, 96); grid 4 (stress, N=48): 'power_t4' = the E1 power spectrum with Student-t(4) latents and noise (rescaled to unit
variance) and 'pow0.8r24' = 24 latent factors (exponent 0.8) with the rank grid capped at 12 (rank-misspecified: unmodelled residual factors).  Rank by held-out likelihood ('cv') and with the true rank
('true_r'); S = greedy A_comp from the fitted model.  usage: e1_d3.py GRID KIND REPS OUT [SEED]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import fa as FA, bselect as SEL, theory as TH

A, B, EE = 5.3, 3.2, -1.7
KS = [int(x) for x in os.environ.get('E1D3_KS', '1,2,3,5,8,12,20').split(',')]      # E1D3_KS / E1D3_HS: extended k grid (results/E1d3x, request idea-review #8 item 3)
HS = [float(x) for x in os.environ.get('E1D3_HS', '0.3,0.6,0.85').split(',')]
RANKS = [0, 1, 2, 3, 4, 6, 8, 12]


def truth(kind, h, N, rng):
    """unit-variance benchmarks: ||l_j||^2 + psi_j = 1, mean latent variance fraction h."""
    if kind.endswith('_t4'):
        kind = kind[:-3]
    if kind == 'one':
        L = np.full((N, 1), np.sqrt(h))
    elif kind == 'block':
        L = np.zeros((N, 4))
        for j in range(N):
            L[j, j * 4 // N] = np.sqrt(h)
    elif kind == 'uneq':                         # block sizes proportional to 24:12:8:4
        sizes = np.round(np.array([24, 12, 8, 4]) / 48 * N).astype(int); sizes[0] += N - sizes.sum()
        L = np.zeros((N, 4)); j = 0
        for b, s in enumerate(sizes):
            L[j:j + s, b] = np.sqrt(h); j += s
    elif kind.startswith('pow'):                 # 'power' = exponent 1.5, r=12 (the E1 family); 'pow0.8' r=8; 'pow2.5' r=16
        a, r = {'power': (1.5, 12), 'pow0.8': (0.8, 8), 'pow2.5': (2.5, 16), 'pow0.8r24': (0.8, 24)}[kind]
        s2 = np.arange(1, r + 1) ** -a; s2 /= s2.sum()
        Q, _ = np.linalg.qr(rng.standard_normal((N, r)))
        L = np.sqrt(N * h * s2)[None, :] * Q
        nrm = (L ** 2).sum(1)
        L = L * np.sqrt(np.minimum(nrm, 0.97) / nrm)[:, None]
    return L, 1 - (L ** 2).sum(1)


def sample(L, psi, n, rng, heavy=False):
    if heavy:                                    # Student-t(4), unit variance (var = 2)
        z = lambda *s: rng.standard_t(4, s) / np.sqrt(2.0)
    else:
        z = lambda *s: rng.standard_normal(s)
    return z(n, L.shape[1]) @ L.T + np.sqrt(psi) * z(n, len(psi))


def run_cell(grid, kind, h, M, N, rep, seed, n_test=1500):
    rng = np.random.default_rng([seed, rep, M, int(h * 100), N, sum(map(ord, kind))])
    L, psi = truth(kind, h, N, rng)
    heavy = kind.endswith('_t4')
    Xh = sample(L, psi, M, rng, heavy); Xt = sample(L, psi, n_test, rng, heavy)
    obs = np.ones(Xh.shape, bool)
    mu = Xh.mean(0); sd = Xh.std(0, ddof=1)
    Xs = (Xh - mu) / sd; Xts = (Xt - mu) / sd
    Ls, ps = L / sd[:, None], psi / sd ** 2
    r_cv, _ = FA.cv_select_rank(Xs, obs, RANKS, seed=rep)
    fits = [('cv', FA.fit_fa(Xs, obs, r_cv, seed=rep))]
    if L.shape[1] != r_cv:
        fits.append(('true_r', FA.fit_fa(Xs, obs, L.shape[1], seed=rep)))
    else:
        fits.append(('true_r', fits[0][1]))
    pb = psi.mean(); c = N / M
    rank_eff = int((np.sort(np.linalg.svd(L, compute_uv=False) ** 2 / pb)[::-1] > np.sqrt(c)).sum())
    out = []
    for tag, pr in fits:
        r = pr['Lam'].shape[1]
        order = SEL.greedy_design(pr, range(N), max(KS), 'A_comp') if r else np.arange(max(KS))
        for k in KS:
            if k > N - 3: continue
            S = order[:k]; T = np.setdiff1d(np.arange(N), S)
            pred = FA.predict_fa(pr, S, Xts[:, S])
            meas = float(((pred[:, T] - Xts[:, T]) ** 2).mean())
            naive = TH.bayes_error(pr['Lam'], pr['psi'], S) if r else float(pr['psi'][T].mean())
            qk = float(r - np.trace(FA.gain_matrix(pr['Lam'], pr['psi'], S)[1])) if r else 0.0
            out.append(dict(grid=grid, kind=kind, h=h, M=M, N=N, rep=rep, k=k, plug=tag, r_fit=r, r_cv=r_cv, rank_eff=rank_eff,
                            r_true=L.shape[1], measured=meas, oracle=TH.bayes_error(Ls, ps, S), naive=naive,
                            fm=TH.forecast_finite_m(pr['Lam'], pr['psi'], M, S, inflate=True), qk=qk,
                            d3=naive * np.exp((A + B * qk) / (M - EE)), mean_pred=float((Xts[:, T] ** 2).mean()), floor_mse=float(ps[T].mean()), floor_hat=float(pr['psi'][T].mean())))   # floor_mse: noise floor of the targets (true psi / sd^2); floor_hat: the fit's own psi on the targets
    return out


if __name__ == '__main__':
    grid, kinds, reps, outdir = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3]), sys.argv[4]
    seed = int(sys.argv[5]) if len(sys.argv) > 5 else 4242
    Ns = {'g1': [48], 'g2': [48], 'g3': [24, 96], 'g4': [48]}[grid]
    os.makedirs(outdir, exist_ok=True)
    rows = []; t0 = time.time()
    for kind in kinds:
        for N in Ns:
            for h in HS:
                for M in [30, 60, 125, 500]:
                    for rep in range(reps):
                        rows += run_cell(grid, kind, h, M, N, rep, seed)
                    print(grid, kind, N, h, M, round(time.time() - t0), flush=True)
        pd.DataFrame(rows).to_parquet(f"{outdir}/d3_{grid}_{'-'.join(kinds)}_s{seed}.parquet")
    print("done", round(time.time() - t0))
