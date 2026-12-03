"""Permutation null for the CV rank curve (E1 / Fig 1): each column's observed values are permuted among its observed rows
(missingness pattern kept), which destroys cross-benchmark dependence; the cell-wise CV error vs rank is recomputed on 5 permutations.
Writes results/tables/structure_cvnull.csv (board, rank, null_lo, null_hi = min/max over permutations of cv_mse, same rows/grid as structure_cv).
usage: python3 src/analyze_structure_null.py [board ...]"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
from bsp import Transform, cv_rank
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board, "olb2_sub": boards.olb2_sub_board, "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
rows = []
for name in (sys.argv[1:] or list(BOARDS)):
    B = BOARDS[name]()
    X = B.X[B.hist_ok]
    N = X.shape[1]
    grid = [r for r in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16) if r < N]
    Z = Transform("z").fit(X).forward(X)
    Z = Z if len(Z) <= 1500 else Z[np.random.default_rng(0).choice(len(Z), 1500, replace=False)]
    rng = np.random.default_rng(5)
    res = []
    for p in range(5):
        Zp = Z.copy()
        for j in range(N):
            o = ~np.isnan(Zp[:, j])
            Zp[o, j] = rng.permutation(Zp[o, j])
        res.append(cv_rank(Zp, grid, kappa=1.0, reps=3, seed=p))
    for r in grid:
        v = [x[r] for x in res]
        rows.append(dict(board=name, rank=r, null_lo=min(v), null_hi=max(v)))
    print(name, flush=True)
    pd.DataFrame(rows).to_csv("results/tables/structure_cvnull.csv", index=False)
