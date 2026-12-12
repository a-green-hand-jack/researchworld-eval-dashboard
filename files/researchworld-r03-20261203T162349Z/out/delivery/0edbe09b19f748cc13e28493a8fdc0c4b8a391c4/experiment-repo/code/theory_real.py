"""(i) spectrum / effective rank of each real matrix; (ii) factor-model prediction of the held-out error curve.
Theory curve: FA(r) fitted on all models (in-sample parameters), MSE_std(k) = mean_{c in targets} psi_c + w_c' P_J w_c
averaged over random designs J drawn from a pool (70% of benchmarks) with a random 30% target set (same geometry as the
'+tgt0.3' protocol) and for the greedy-A design chosen with the same fitted model.
usage: python theory_real.py OUTDIR"""
import warnings, sys, os
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from hbp.data import LOADERS
from hbp.core import standardise, greedy_A
from hbp.fa import fa_em, fa_cov, fa_impute

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30]
spec_rows, th_rows, eig_rows, fit_rows = [], [], [], []
for name in ["mteb_eng_v2", "mteb_eng_v1", "mteb_multi", "olb", "helm_lite", "mteb_sparse"]:
    ds = LOADERS[name](); X = ds["X"]; M, N = X.shape
    mu, sd = standardise(X); Z = (X - mu) / sd
    fit3 = fa_em(Z, min(3, N // 2), iters=150)
    Xh = fa_impute(Z, fit3)
    R = np.corrcoef(Xh.T); ev = np.sort(np.linalg.eigvalsh(R))[::-1]
    p = ev / ev.sum()
    eig_rows += [(name, i + 1, float(e)) for i, e in enumerate(ev)]
    spec_rows.append((name, M, N, float(np.isnan(X).mean()), *[float(p[:i].sum()) for i in (1, 2, 3, 5, 8)], float(ev.sum() ** 2 / (ev ** 2).sum())))
    if name in ("mteb_sparse",): continue
    rng = np.random.default_rng(0)
    for r in [1, 2, 3, 4, 6, 8]:
        if r > max(1, N // 2): continue
        f = fa_em(Z, r, iters=200); W, psi = f["W"], f["psi"]
        S = fa_cov(f)
        fit_rows.append((name, r, float(psi.mean()), float(np.median(psi)), float((W ** 2).sum(1).mean())))
        for rep in range(100 if N > 10 else 30):
            nt = max(1, int(round(0.3 * N))) if N > 10 else 2
            tgt = rng.choice(N, nt, replace=False); pool = np.setdiff1d(np.arange(N), tgt)
            order_g = greedy_A(S, len(pool), avail=np.isin(np.arange(N), pool))
            for k in KS:
                if k > len(pool) - 1 or k >= N - 1: continue
                for sel in ("random", "greedyA_fa"):
                    J = rng.permutation(pool)[:k] if sel == "random" else np.array(order_g[:k])
                    A = np.eye(r) + (W[J] / psi[J][:, None]).T @ W[J]; P = np.linalg.inv(A)
                    m = float(np.mean(psi[tgt] + np.einsum("cr,rs,cs->c", W[tgt], P, W[tgt])))
                    th_rows.append((name, r, k, sel, rep, m))
pd.DataFrame(eig_rows, columns=["dataset", "index", "eigenvalue_corr_imputed"]).to_csv(f"{out}/eigenvalues_real.csv", index=False)
pd.DataFrame(fit_rows, columns=["dataset", "r", "mean_psi", "median_psi", "mean_communality"]).to_csv(f"{out}/fa_fit_real.csv", index=False)
pd.DataFrame(spec_rows, columns=["dataset", "M", "N", "missing_frac", "var_top1", "var_top2", "var_top3", "var_top5", "var_top8", "participation_ratio"]).to_csv(f"{out}/spectra.csv", index=False)
t = pd.DataFrame(th_rows, columns=["dataset", "r", "k", "sel", "rep", "mse_std_theory"])
t.groupby(["dataset", "r", "k", "sel"]).mse_std_theory.mean().reset_index().to_csv(f"{out}/theory_curves_real.csv", index=False)
