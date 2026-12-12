"""How much of each design-vs-comparator gap survives on a common target set (experiment-repo#11, finding 1).
Merges results/tables/commoncells_<board>.csv into commoncells.csv and joins, per (board, split, imputer, k, rival):
  own_*      the headline contrast (each selector scored on the benchmarks it leaves unrevealed; analyze_commoncells.py 'own' columns, same rows),
  common_*   the contrast on the cells revealed by neither selector (analyze_commoncells.py), family-cluster paired bootstrap CI,
  part_*     the fixed-target partition contrast (analyze_partition.py; random and greedy_reg only), part_seeds-averaged, CI of the seed-averaged contrast.
survive = common / own (NaN if own <= 0.01).  verdict (from the two paired CIs): 'holds' = common-cell CI above 0; 'reversed' = common-cell CI below 0;
'lost' = the own-target gap was above 0 but the common-cell CI includes 0; 'n.s.' = neither gap distinguishable from 0.   Output results/tables/target_confound.csv, commoncells.csv.
python3 src/summarize_target_confound.py
"""
import glob
import numpy as np, pandas as pd

cc = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("results/tables/commoncells_*.csv"))], ignore_index=True)
cc.to_csv("results/tables/commoncells.csv", index=False)
T = cc.rename(columns={"d_own": "own_d", "d_own_lo": "own_lo", "d_own_hi": "own_hi", "d_common": "common_d", "d_common_lo": "common_lo", "d_common_hi": "common_hi",
                       "n_cells": "common_cells_per_row", "n_rows": "common_rows"})
T = T[["board", "split", "imp", "k", "rival", "common_rows", "common_cells_per_row", "n_fam", "skill_A_common", "skill_X_common", "common_d", "common_lo", "common_hi",
       "own_d", "own_lo", "own_hi"]]
try:
    P = pd.read_csv("results/tables/partition.csv")
    P = P[P.rival.isin(["random", "greedy_reg"])][["board", "split", "imp", "k", "rival", "n_seeds", "d", "d_lo", "d_hi", "d_seed_min", "d_seed_max"]]
    P = P.rename(columns={"n_seeds": "part_seeds", "d": "part_d", "d_lo": "part_lo", "d_hi": "part_hi", "d_seed_min": "part_seed_min", "d_seed_max": "part_seed_max"})
    T = T.merge(P, on=["board", "split", "imp", "k", "rival"], how="left")
except FileNotFoundError:
    pass
T["survive"] = np.where(T.own_d > 0.01, T.common_d / T.own_d, np.nan)
T["verdict"] = np.where(T.common_lo > 0, "holds", np.where(T.common_hi < 0, "reversed", np.where(T.own_lo > 0, "lost", "n.s.")))
T.to_csv("results/tables/target_confound.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
x = T[(T.imp == "fa") & T.k.isin([1, 2, 3, 5, 10])]
print(x[["board", "split", "k", "rival", "common_cells_per_row", "own_d", "common_d", "common_lo", "common_hi", "survive", "verdict"] +
        [c for c in ("part_d", "part_lo", "part_hi") if c in x]].round(3).to_string())
