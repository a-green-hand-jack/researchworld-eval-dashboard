"""Pairwise overlap of every board (experiment-repo#14): number of models that report both of two tasks, over the task pairs of the full matrix, and the share of complete rows.
The raw pairwise-complete covariance (bsp.pairwise_cov, PSD-projected) needs no complete rows, only overlapping pairs.  -> results/tables/pairwise_overlap.csv
python3 src/pairwise_overlap.py"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import boards as b
BOARDS = {"mteb_eng": lambda: b.mteb_board("eng"), "mteb_wide": lambda: b.mteb_board("wide"), "olb_mmlu57": lambda: b.olb_board("mmlu57"), "olb_all62": lambda: b.olb_board("all62"),
          "olb_head6": lambda: b.olb_board("head6"), "olb2_head6": b.olb2_board, "olb2_sub": b.olb2_sub_board, "helm_lite": b.helm_board,
          "bcb_complete": lambda: b.bcb_board("complete"), "bcb_instruct": lambda: b.bcb_board("instruct")}
rows = []
for nm, f in BOARDS.items():
    X = f().X; m = ~np.isnan(X); n = m.T.astype(float) @ m.astype(float); iu = np.triu_indices(X.shape[1], 1)
    rows.append(dict(board=nm, models=X.shape[0], tasks=X.shape[1], complete_rows=int(m.all(1).sum()), observed_share=float(m.mean()), pair_n_min=int(n[iu].min()),
                     pair_n_median=float(np.median(n[iu])), pairs_with_n_lt_10=int((n[iu] < 10).sum()), pairs=len(iu[0])))
T = pd.DataFrame(rows); T.to_csv("results/tables/pairwise_overlap.csv", index=False); print(T.round(3).to_string())
