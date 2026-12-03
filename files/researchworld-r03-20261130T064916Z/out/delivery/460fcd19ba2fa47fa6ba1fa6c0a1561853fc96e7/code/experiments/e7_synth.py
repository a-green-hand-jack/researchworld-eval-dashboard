"""E7a / H5: synthetic matrices with known (Lambda, Psi). Measured error(k) of greedy selection + fitted-FA prediction versus
 (i) the Bayes curve with true parameters and (ii) the finite-history effective-model curve of the BBP conjecture.
usage: python3 experiments/e7_synth.py <rep_start> <rep_end> <out.csv> [cv]"""
import sys, os, itertools, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from fa import FA, select_rank
from synth import *
import bsel

r0, r1, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
use_cv = len(sys.argv) > 4 and sys.argv[4] == "cv"
N = 80; ks = [1, 2, 3, 5, 8, 12, 20]; n_test = 600
rows = []
for rep in range(r0, r1):
    for spec, rho1, M in itertools.product(["one", "block", "power1"], [8, 32, 128], [30, 60, 125, 500]):
        rng = np.random.default_rng(zlib.crc32(repr((rep, spec, rho1, M)).encode()))
        L, psi, rho = make_params(spec, N, rho1, rng)
        X = sample(L, psi, M, rng); Xt = sample(L, psi, n_test, rng)
        r_true = L.shape[1]
        # true-parameter greedy selection (the floor)
        class F:  # minimal FA-like holder for true parameters
            pass
        ft = FA(r_true); ft.L, ft.psi, ft.mu = L, psi, np.zeros(N)
        ctx_t = dict(fa=ft, Xh=X, rng=rng, cand=None, cost=np.ones(N))
        Sfull_t = bsel.greedy_aopt_sel(ctx_t, max(ks), "comp")
        Le, psie = effective_params(L, psi, rho, M)
        fe = FA(Le.shape[1]); fe.L, fe.psi, fe.mu = Le, psie, np.zeros(N)
        fits = {}
        mu = X.mean(0); Xs = (X - mu) / X.std(0)  # standardised like the real pipeline (fit & rank on history only)
        # NOTE: standardisation rescales benchmarks; the generative L, psi are in the unstandardised units, so errors are computed
        # on the *unstandardised* scale by using the fitted model on centred data (no per-benchmark scaling) to match theory.
        Xc = X - mu; Xtc = Xt - mu
        fits["fa_rtrue"] = FA(r_true).fit(Xc)
        if use_cv:
            rc, _ = select_rank(Xc, range(0, 11), seed=rep)
            fits["fa_cv"] = FA(rc).fit(Xc)
        for name, fa in fits.items():
            ctx = dict(fa=fa, Xh=Xc, rng=rng, cand=None, cost=np.ones(N))
            Sfull = bsel.greedy_aopt_sel(ctx, max(ks), "comp") if fa.r > 0 else list(rng.choice(N, max(ks), replace=False))
            for k in ks:
                S = Sfull[:k]; T = np.setdiff1d(np.arange(N), S)
                meas = np.sqrt(((fa.predict(Xtc[:, S], S)[:, T] - Xtc[:, T]) ** 2).mean())
                St = Sfull_t[:k]
                bayes = np.sqrt(bayes_err_curve(L, psi, [St])[0])
                # bayes error of the *selected-by-fitted* set under true params (selection loss only)
                bayes_sel = np.sqrt(bayes_err_curve(L, psi, [S])[0])
                eff = np.sqrt(bayes_err_curve(Le, psie, [S])[0]) if Le.shape[1] > 0 else np.sqrt(psie[T].mean())
                lowb = np.sqrt((psi[T].sum() + np.sort(np.linalg.eigvalsh(L[T].T @ L[T]))[::-1][k:].sum()) / len(T))
                rows.append(dict(rep=rep, spectrum=spec, rho1=rho1, M=M, fit=name, r_hat=fa.r, k=k, measured=meas, bayes_true=bayes,
                                 bayes_sel=bayes_sel, effective=eff, lower_bound=lowb, r_eff=Le.shape[1], r_true=r_true))
    pd.DataFrame(rows).to_csv(out, index=False)
    print("rep", rep, flush=True)
