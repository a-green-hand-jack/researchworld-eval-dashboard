"""Design vs the model-free greedy regression (experiment-repo#13, finding 1): results/tables/greedy_raw_contrast.csv.
Merges commoncells_raw_<suite>.csv (src/rawrun.sh: Aout, greedy_reg and greedy_raw with the fa imputer, LOFO and temporal, ten boards) and gives, per (board, split, k, rival in
greedy_raw, greedy_reg): the common-cell contrast d_common = skill(design) - skill(rival) on the cells revealed by neither, its family-cluster paired bootstrap CI (B = 2000), the own-target
contrast, and the verdict of target_confound.csv (holds / reversed / lost / n.s.).  greedy_reg is the selector of the protocol (covariance of the factor-completed history; reproduces
target_confound.csv exactly); greedy_raw is greedy regression on the raw pairwise-complete sample covariance, with no factor completion.
python3 src/summarize_greedy_raw.py"""
import glob
import numpy as np, pandas as pd
T = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("results/tables/commoncells_raw_*.csv"))], ignore_index=True)
T = T.rename(columns={"d_common": "common_d", "d_common_lo": "common_lo", "d_common_hi": "common_hi", "d_own": "own_d", "d_own_lo": "own_lo", "d_own_hi": "own_hi", "n_cells": "common_cells_per_row", "n_rows": "common_rows"})
T["verdict"] = np.where(T.common_lo > 0, "holds", np.where(T.common_hi < 0, "reversed", np.where(T.own_lo > 0, "lost", "n.s.")))
T = T[["board", "split", "imp", "k", "rival", "common_rows", "common_cells_per_row", "n_fam", "skill_A_common", "skill_X_common", "common_d", "common_lo", "common_hi",
       "skill_A_own", "skill_X_own", "own_d", "own_lo", "own_hi", "verdict"]].sort_values(["board", "split", "rival", "k"])
T.to_csv("results/tables/greedy_raw_contrast.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
x = T[(T.split == "lofo") & T.k.isin([2, 3, 5, 10])]
print(x.pivot_table(index=["board", "k"], columns="rival", values=["common_d", "common_lo", "common_hi"]).round(3).to_string())

# ---- compact table at the k of Tab C (experiment-repo#14): design vs each greedy regression, the skill of each, and which of the two covariances gives the stronger comparator
R = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("results/tables/rawvsreg_*.csv"))], ignore_index=True)       # A role = greedy_reg, rival = greedy_raw (src/rawvsreg.sh)
R = R.rename(columns={"d_common": "reg_minus_raw_common", "d_common_lo": "rr_lo", "d_common_hi": "rr_hi", "d_own": "reg_minus_raw_own", "d_own_lo": "rr_own_lo", "d_own_hi": "rr_own_hi"})
R["stronger"] = np.where(R.rr_lo > 0, "completed", np.where(R.rr_hi < 0, "raw", "tie"))
R = R[["board", "split", "k", "reg_minus_raw_common", "rr_lo", "rr_hi", "reg_minus_raw_own", "rr_own_lo", "rr_own_hi", "stronger"]]
R.to_csv("results/tables/greedy_raw_vs_completed.csv", index=False)
W = T.pivot_table(index=["board", "split", "k"], columns="rival", values=["common_d", "common_lo", "common_hi", "own_d", "own_lo", "own_hi", "skill_X_own", "skill_X_common"], aggfunc="first")
W.columns = [f"{'raw' if r == 'greedy_raw' else 'reg'}_{v}" for v, r in W.columns]
W = W.reset_index()
W["skill_A_own"] = T[T.rival == "greedy_raw"].set_index(["board", "split", "k"]).skill_A_own.reindex(pd.MultiIndex.from_frame(W[["board", "split", "k"]])).values
W["verdict_raw"] = T[T.rival == "greedy_raw"].set_index(["board", "split", "k"]).verdict.reindex(pd.MultiIndex.from_frame(W[["board", "split", "k"]])).values
W["verdict_reg"] = T[T.rival == "greedy_reg"].set_index(["board", "split", "k"]).verdict.reindex(pd.MultiIndex.from_frame(W[["board", "split", "k"]])).values
W = W.merge(R, on=["board", "split", "k"], how="left")
six = W.board.isin(["olb_head6", "olb2_head6"])
C = W[(six & W.k.isin([3, 4])) | (~six & W.k.isin([3, 10]))].sort_values(["board", "split", "k"])
C.to_csv("results/tables/greedy_raw_tabC.csv", index=False)
print(C[["board", "split", "k", "raw_common_d", "raw_common_lo", "raw_common_hi", "verdict_raw", "reg_common_d", "reg_common_lo", "reg_common_hi", "raw_skill_X_own", "reg_skill_X_own", "reg_minus_raw_common", "rr_lo", "rr_hi", "stronger"]].round(3).to_string())
C = C.copy(); C["design_minus_strongest_common"] = C[["raw_common_d", "reg_common_d"]].min(axis=1)
C["design_minus_strongest_is"] = np.where(C.raw_common_d < C.reg_common_d, "raw", np.where(C.raw_common_d > C.reg_common_d, "completed", "same"))
C.to_csv("results/tables/greedy_raw_tabC.csv", index=False)
print(C.groupby("board").apply(lambda g: pd.Series(dict(cells=len(g), raw_holds=(g.verdict_raw == "holds").sum(), raw_reversed=(g.verdict_raw == "reversed").sum(), reg_holds=(g.verdict_reg == "holds").sum(),
      reg_reversed=(g.verdict_reg == "reversed").sum(), stronger_raw=(g.stronger == "raw").sum(), stronger_completed=(g.stronger == "completed").sum(), min_d_strongest=g.design_minus_strongest_common.min()))).to_string())
