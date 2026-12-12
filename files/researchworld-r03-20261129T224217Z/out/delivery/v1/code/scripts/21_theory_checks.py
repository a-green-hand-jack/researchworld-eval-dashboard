"""Theory checks (T3): the code checks of (a), the lower bound (c), greedy versus optimum and the submodularity ratio (e),
and the stability of the selected set, on random instances and on the history-fitted models of the real matrices.
python scripts/21_theory_checks.py OUT_PREFIX [--data mteb_A|oll]
Writes OUT_PREFIX_{code,bound,greedy_opt,gamma,stability}.csv
"""
import os, sys, argparse, itertools
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import data as dd
import methods as mt
from fa import FA, greedy_fa
from methods import f_A, brute_force_best

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', default='mteb_A')
args = ap.parse_args()
rng = np.random.default_rng(2024)


def P_of(Lam, psi, S):
    r = Lam.shape[1]
    if len(S) == 0: return np.eye(r)
    Ls = Lam[list(S)]
    return np.linalg.inv(np.eye(r) + (Ls / psi[list(S), None]).T @ Ls)


# ------------------------------------------------------------------ (a) code checks on random instances
rows = []
for t in range(200):
    N, r = int(rng.integers(8, 40)), int(rng.integers(1, 6))
    Lam = rng.standard_normal((N, r)) * rng.uniform(0.3, 1.5); psi = rng.uniform(0.05, 1.5, N)
    fa = FA(r); fa.Lam, fa.psi, fa.mu = Lam, psi, np.zeros(N)
    S = list(rng.choice(N, int(rng.integers(1, min(10, N - 2))), replace=False))
    T = np.array([j for j in range(N) if j not in S])
    C = Lam @ Lam.T + np.diag(psi)
    schur = np.trace(C[np.ix_(T, T)] - C[np.ix_(T, S)] @ np.linalg.solve(C[np.ix_(S, S)], C[np.ix_(S, T)]))
    closed = fa.expected_sq_error(S, T)
    # greedy gain formula against the explicit difference of the objective
    Pp = P_of(Lam, psi, S); W = Lam.T @ Lam
    j = int(rng.choice(T)); l = Lam[j]
    gain_formula = float(l @ Pp @ W @ Pp @ l / (psi[j] + l @ Pp @ l))
    gain_direct = f_A(Lam, psi, S + [j]) - f_A(Lam, psi, S)
    # Monte Carlo of the Bayes error
    Z = rng.standard_normal((20000, r)); E = rng.standard_normal((20000, N)) * np.sqrt(psi)
    X = Z @ Lam.T + E
    m, _ = fa.predict_many(X[:, S], S)
    mc = ((m[:, T] - X[:, T]) ** 2).sum(1).mean()
    rows.append(dict(abs_err_schur=abs(schur - closed), rel_err_mc=abs(mc - closed) / closed, abs_err_gain=abs(gain_formula - gain_direct)))
pd.DataFrame(rows).describe().to_csv(args.out + '_code.csv')
print('code checks', pd.DataFrame(rows).max().to_dict())

# ------------------------------------------------------------------ (c) spectrum-general bound: random instances
rows = []
for a in (0, 1, 2):
    for t in range(60):
        N, r, k = 24, 6, 4
        Lam = rng.standard_normal((N, r)) * (np.arange(1, r + 1) ** (-float(a)))
        psi = rng.uniform(0.2, 1.0, N)
        S = greedy_fa(Lam, psi, k)
        W = Lam.T @ Lam
        lat = float(np.trace(W @ P_of(Lam, psi, S)))
        ev = np.sort(np.linalg.eigvalsh(W))[::-1]
        tail = float(ev[k:].sum())
        # a random set must satisfy it too
        S2 = list(rng.choice(N, k, replace=False)); lat2 = float(np.trace(W @ P_of(Lam, psi, S2)))
        rows.append(dict(a=a, greedy_latent=lat, tail=tail, holds=lat >= tail - 1e-9, holds_random=lat2 >= tail - 1e-9, ratio=lat / max(tail, 1e-12)))
B = pd.DataFrame(rows)
B.to_csv(args.out + '_bound_random.csv', index=False)
print('bound on random instances: holds', B.holds.mean(), B.holds_random.mean(), 'median ratio', B.groupby('a').ratio.median().to_dict())

# ------------------------------------------------------------------ real fitted models
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
X = D['X']
if args.data == 'oll':
    X = X[np.sort(np.random.default_rng(7).choice(len(X), 1500, replace=False))]
mu, sd = X.mean(0), X.std(0) + 1e-9
Z = (X - mu) / sd
N = Z.shape[1]
r, ll = mt.choose_rank_fa(Z, [q for q in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16) if q < min(Z.shape) // 2], seed=1)
fa = FA(r).fit(Z)
Lam, psi = fa.Lam, fa.psi
print('fitted rank', r, 'N', N, 'psi mean', psi.mean())
types = D['types']

# bound on the real fitted model, all-benchmark weight and every group weight
rows = []
for k in (1, 2, 3, 5, 8, 12, 20):
    for name, T in [('all', np.arange(N))] + [(f'grp-{g}', np.where(types == g)[0]) for g in sorted(set(types)) if (types == g).sum() >= 8]:
        W = Lam[T].T @ Lam[T]
        cand = np.setdiff1d(np.arange(N), T) if name != 'all' else np.arange(N)
        if len(cand) <= k: continue
        S = greedy_fa(Lam, psi, k, cand, W=W)
        lat = float(np.trace(W @ P_of(Lam, psi, S)))
        ev = np.sort(np.linalg.eigvalsh(W))[::-1]
        Sr =list(rng.choice(cand, k, replace=False)); lat_r = float(np.trace(W @ P_of(Lam, psi, Sr)))
        rows.append(dict(target=name, k=k, greedy_latent=lat, random_latent=lat_r, tail=float(ev[k:].sum()), total=float(np.trace(W)),
                         ratio=lat / max(float(ev[k:].sum()), 1e-12), holds=lat >= ev[k:].sum() - 1e-9))
pd.DataFrame(rows).to_csv(args.out + '_bound_real.csv', index=False)
print('real bound holds', pd.DataFrame(rows).holds.all())


def swap_search(Lam, psi, S0, cand, W, iters=30):
    S = list(S0); best = f_A(Lam, psi, S, W)
    for _ in range(iters):
        imp = False
        for a in range(len(S)):
            for j in cand:
                if j in S: continue
                S2 = S.copy(); S2[a] = j
                f = f_A(Lam, psi, S2, W)
                if f > best + 1e-12: best, S, imp = f, S2, True
        if not imp: break
    return S, best


# ------------------------------------------------------------------ (e) greedy vs optimum
rows = []
for pool_id in range(6):
    pool = np.sort(rng.choice(N, 40, replace=False))
    for tname, T in [('all', None)] + [(f'grp-{g}', np.where(types == g)[0]) for g in sorted(set(types)) if (types == g).sum() >= 12][:3]:
        if T is None: W, cand = Lam.T @ Lam, pool
        else:
            W = Lam[T].T @ Lam[T]; cand = np.setdiff1d(pool, T)
            if len(cand) < 12: continue
        for k in (2, 3, 4):
            Sg = greedy_fa(Lam, psi, k, cand, W=W)
            fg = f_A(Lam, psi, Sg, W)
            So, fo = brute_force_best(Lam, psi, k, cand, W=W)
            rows.append(dict(kind='exhaustive', pool=pool_id, target=tname, k=k, ratio=fg / fo, greedy=fg, opt=fo))
# swap local search beyond: full candidate pool
for tname, T in [('all', None)] + [(f'grp-{g}', np.where(types == g)[0]) for g in sorted(set(types)) if (types == g).sum() >= 12][:3]:
    if T is None: W, cand = Lam.T @ Lam, np.arange(N)
    else: W = Lam[T].T @ Lam[T]; cand = np.setdiff1d(np.arange(N), T)
    for k in (5, 8, 12, 20):
        if len(cand) <= k + 2: continue
        Sg = greedy_fa(Lam, psi, k, cand, W=W); fg = f_A(Lam, psi, Sg, W)
        S2, f2 = swap_search(Lam, psi, Sg, cand, W)
        rr = []
        for _ in range(5):
            S0 = list(rng.choice(cand, k, replace=False)); Sx, fx = swap_search(Lam, psi, S0, cand, W); rr.append(fx)
        fo = max([f2] + rr)
        rows.append(dict(kind='local_search', pool=-1, target=tname, k=k, ratio=fg / fo, greedy=fg, opt=fo))
G = pd.DataFrame(rows); G.to_csv(args.out + '_greedy_opt.csv', index=False)
print(G.groupby(['kind', 'k']).ratio.agg(['min', 'mean']).round(4))

# ------------------------------------------------------------------ submodularity ratio
Cm = Lam @ Lam.T + np.diag(psi)
dm = np.sqrt(np.diag(Cm)); R = Cm / np.outer(dm, dm)
gamma_crude = float(np.min(psi / np.diag(Cm)))


def lam_min_subsets(R, size, rng, n_random=2000, n_ls=20):
    N = R.shape[0]
    best = np.inf
    for _ in range(n_random):
        S = rng.choice(N, size, replace=False)
        best = min(best, np.linalg.eigvalsh(R[np.ix_(S, S)])[0])
    # local search for the worst subset
    for _ in range(n_ls):
        S = list(rng.choice(N, size, replace=False)); cur = np.linalg.eigvalsh(R[np.ix_(S, S)])[0]
        for _ in range(10):
            imp = False
            for a in range(size):
                for j in rng.choice(N, 30, replace=False):
                    if j in S: continue
                    S2 = S.copy(); S2[a] = j
                    v = np.linalg.eigvalsh(R[np.ix_(S2, S2)])[0]
                    if v < cur - 1e-12: cur, S, imp = v, S2, True
            if not imp: break
        best = min(best, cur)
    return float(best)


rows = []
for k in (2, 3, 4, 5, 8, 12):
    # exhaustive worst-case for tiny subsets on a 24-benchmark pool, estimate by sampling+search otherwise
    gam_r = lam_min_subsets(R, min(2 * k, N), rng)
    gamma_rest = max(gam_r, 0.0)
    rows.append(dict(k=k, gamma_crude=gamma_crude, lambda_min_2k_estimate=gam_r, bound_crude=1 - np.exp(-gamma_crude),
                     bound_restricted=1 - np.exp(-gamma_rest)))
Gm = pd.DataFrame(rows); Gm.to_csv(args.out + '_gamma.csv', index=False); print(Gm.round(4))

# ------------------------------------------------------------------ stability of the selected set over history resamples
rows = []
M = Z.shape[0]
sets = {k: [] for k in (3, 5, 12)}
full = {k: set(greedy_fa(Lam, psi, k)) for k in sets}
for b in range(30):
    ix = rng.choice(M, M, replace=True)
    fb = FA(r).fit(Z[ix])
    o = greedy_fa(fb.Lam, fb.psi, max(sets))
    for k in sets: sets[k].append(set(o[:k]))
for k, L in sets.items():
    jac = [len(a & b) / len(a | b) for a, b in itertools.combinations(L, 2)]
    ov = [len(a & full[k]) / k for a in L]
    rows.append(dict(k=k, mean_pairwise_jaccard=float(np.mean(jac)), mean_overlap_with_full=float(np.mean(ov))))
pd.DataFrame(rows).to_csv(args.out + '_stability.csv', index=False); print(pd.DataFrame(rows).round(3))
print('done')
