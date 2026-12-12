"""H5' (real data): the H1 rank clause with rank_eff from the spike inversion (src/r5.py spike_forecast: noise scale from the bulk median
of the whitened spectrum, rho_hat by inverting ell = (1 + rho)(1 + c/rho); rank_eff = #{rho_hat > sqrt(c)}), against (i) the likelihood-selected
rank and (ii) the rank that minimises the held-out RMSE of the factor predictor at k = 12 (greedy A set, fixed random 25% target set;
all models outside the history are held out, at most 300).  Fresh draws default_rng(5000+rep) (scripts/22_rank_check.py used 300+rep).
python scripts/44_r5_rank.py OUT.csv --data mteb_A|oll [--reps 20]
"""
import os, sys, argparse
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import data as dd, methods as mt, r5
from fa import FA

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', default='mteb_A'); ap.add_argument('--reps', type=int, default=20)
args = ap.parse_args()
D = dd.load_mteb('A') if args.data == 'mteb_A' else dd.load_oll()
X = D['X']; Mtot, N = X.shape
Ms = [30, 45, 60, 85] if args.data == 'mteb_A' else [60, 125, 250, 500, 1000]
RANKS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20)
K = 12
rows = []
for rep in range(args.reps):
    rng = np.random.default_rng(5000 + rep)
    perm = rng.permutation(Mtot)
    T0 = np.sort(rng.choice(N, int(round(0.25 * N)), replace=False)); cand = np.setdiff1d(np.arange(N), T0)
    for M in Ms:
        if M > Mtot * 0.8 + 1: continue
        Xh_raw = X[perm[:M]]
        te = perm[M:][:300]
        mu, sd = Xh_raw.mean(0), Xh_raw.std(0) + 1e-9
        Z, Zt = (Xh_raw - mu) / sd, (X[te] - mu) / sd
        ranks = [q for q in RANKS if q < M // 2 and q < N // 2]
        r, ll = mt.choose_rank_fa(Z, ranks, folds=5, seed=rep)
        fa = FA(r).fit(Z)
        _, q_spike = r5.spike_forecast(Z, fa.psi, np.arange(K), np.arange(K, 2 * K))
        c = N / M
        # held-out RMSE at k = 12 by rank
        err = {}
        for q in ranks:
            f = FA(q).fit(Z)
            S = r5.greedy_A_multi(f.Lam, f.psi, K, cand)[:K]
            P = f.predict_many(Zt[:, S], S, T0)[0]
            err[q] = float(((P - Zt[:, T0]) ** 2).mean())
        r_rmse = min(err, key=err.get)
        fail = lambda ref: bool(abs(q_spike - ref) > (1 if ref <= 3 else 2))
        rows.append(dict(matrix=args.data, rep=rep, M=M, N=N, c=c, r_lik=r, rank_eff_spike=q_spike, r_rmse12=r_rmse, rmse12_at_rlik=err.get(r, np.nan),
                         rmse12_at_best=err[r_rmse], fail_vs_lik=fail(r), fail_vs_rmse12=fail(r_rmse), n_test=len(te)))
        print(rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(args.out, index=False)
