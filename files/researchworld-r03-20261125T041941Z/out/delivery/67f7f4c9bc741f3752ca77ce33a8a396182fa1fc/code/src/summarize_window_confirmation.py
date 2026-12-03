"""Held-out confirmation of the window-calibrated stopping rule (experiment-repo#11, finding 4).
The window rule (win_W, win_WW1) was designed after four rules failed on the MTEB blocks B1/B2. The OLB boards never entered its design,
so B1-B3 there (and B3, a third earlier cut, on the boards where it exists) are held-out blocks.
Reads results/tables/stopping_shift_summary.csv (summarize_stopping_shift.py); writes results/tables/window_confirmation.csv
(per board, block, imputer, alpha, rule: pass_stop, share of tolerances covered, n tolerances stopped, designed_on) and prints the tally."""
import pandas as pd

d = pd.read_csv("results/tables/stopping_shift_summary.csv")
d = d[(d.tol_set == "paper") & d.rule.isin(["plain_L", "recent_L", "recw_L", "rho_L", "win_W", "win_WW1"])].copy()
d["designed_on"] = d.board.str.startswith("mteb") & d.block.isin(["B1_temporal", "B2_pseudo"])
cols = ["board", "block", "imp", "alpha", "rule", "designed_on", "n_tol", "n_tol_stop", "cover_ok_stop", "pass_stop", "mean_cov_stop", "min_cov_stop"]
d[cols].to_csv("results/tables/window_confirmation.csv", index=False)
t = d.groupby(["designed_on", "imp", "alpha", "rule"]).agg(blocks=("pass_stop", "size"), passed=("pass_stop", "sum")).reset_index()
print(t[t.imp == "fa"].pivot_table(index=["designed_on", "alpha"], columns="rule", values="passed").to_string())
print("blocks per cell:", t.blocks.max())
