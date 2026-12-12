"""E1: structure of each board (full history = all rows with >= minobs observed cells; no test split involved).

Outputs (results/tables):
  structure_cv.csv      cell-wise held-out CV error vs rank, per board x transform (rank 0 = column mean)
  structure_pa.csv      parallel analysis: eigenvalues of the correlation matrix of the dense block vs the 95th percentile
                        of the permutation null (each column permuted independently), per board
  structure_fit.csv     per board: chosen rank r (z), r_eff = (sum e)^2/sum e^2 over eigenvalues e of Lambda^T Lambda,
                        spread of single-benchmark SNR s_j = |lam_j|^2/psi_j (quantiles) and of psi_j, k_min(eps) of THEORY.md T2
usage: python3 src/analyze_structure.py [board ...]
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
from bsp import Transform, FA, cv_rank

OUT = "results/tables"
os.makedirs(OUT, exist_ok=True)
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board, "olb2_sub": boards.olb2_sub_board, "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
names = sys.argv[1:] or list(BOARDS)
cv_rows, pa_rows, fit_rows = [], [], []
for name in names:
    B = BOARDS[name]()
    X = B.X[B.hist_ok]
    N = X.shape[1]
    grid = [r for r in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16) if r < N]
    for tr in ["z", "logit", "rank"]:
        tf = Transform(tr).fit(X)
        Z = tf.forward(X)
        sub = Z if len(Z) <= 1500 else Z[np.random.default_rng(0).choice(len(Z), 1500, replace=False)]
        cv = cv_rank(sub, grid, kappa=1.0, reps=3, seed=0)
        for r, e in cv.items():
            cv_rows.append(dict(board=name, transform=tr, rank=r, cv_mse=e, rel_to_mean=e / cv[0], n_rows=len(Z), N=N))
    # parallel analysis on the dense block (z-scored)
    D = B.X[B.dense]
    if len(D) > N + 5:
        Zd = (D - D.mean(0)) / (D.std(0) + 1e-9)
        ev = np.sort(np.linalg.eigvalsh(np.corrcoef(Zd.T)))[::-1]
        rng = np.random.default_rng(0)
        null = np.array([np.sort(np.linalg.eigvalsh(np.corrcoef(
            np.stack([rng.permutation(Zd[:, j]) for j in range(N)], 1).T)))[::-1] for _ in range(200)])
        q95 = np.percentile(null, 95, axis=0)
        for i in range(min(N, 15)):
            pa_rows.append(dict(board=name, comp=i + 1, eig=ev[i], null95=q95[i], above=bool(ev[i] > q95[i]), n_dense=len(D), N=N))
        n_pa = int(np.sum(np.cumprod(ev > q95)))
        pr = float(ev.sum() ** 2 / (ev ** 2).sum())
    else:
        n_pa, pr = np.nan, np.nan
    # FA fit at the CV-chosen z rank
    tf = Transform("z").fit(X)
    Z = tf.forward(X)
    cvz = {r["rank"]: r["cv_mse"] for r in cv_rows if r["board"] == name and r["transform"] == "z" and r["rank"] > 0}
    r = min(cvz, key=cvz.get)
    fa = FA(r, kappa=1.0, seed=0).fit(Z)
    s = (fa.L ** 2).sum(1) / fa.psi
    sv = np.sort(s)[::-1]
    e = np.linalg.eigvalsh(fa.L.T @ fa.L)
    reff = float(e.sum() ** 2 / (e ** 2).sum())
    row = dict(board=name, N=N, n_hist=len(Z), n_dense=int(B.dense.sum()), r_cv=r, r_parallel=n_pa, participation_ratio_corr=pr,
               r_eff=reff, psi_q10=np.percentile(fa.psi, 10), psi_med=np.median(fa.psi), psi_q90=np.percentile(fa.psi, 90),
               psi_cv=float(fa.psi.std() / fa.psi.mean()), s_q10=np.percentile(s, 10), s_med=np.median(s), s_q90=np.percentile(s, 90),
               s_max=s.max(), lam_var_share=float((fa.L ** 2).sum() / ((fa.L ** 2).sum() + fa.psi.sum())))
    cs = np.cumsum(sv)
    for eps in (0.5, 0.25, 0.1):
        thr = r * (1 / eps - 1)
        idx = np.where(cs >= thr)[0]
        row[f"kmin_eps{eps}"] = int(idx[0] + 1) if len(idx) else np.nan
    fit_rows.append(row)
    print(name, r, n_pa, round(reff, 2), flush=True)
pd.DataFrame(cv_rows).to_csv(f"{OUT}/structure_cv.csv", index=False)
pd.DataFrame(pa_rows).to_csv(f"{OUT}/structure_pa.csv", index=False)
pd.DataFrame(fit_rows).to_csv(f"{OUT}/structure_fit.csv", index=False)
