"""Summary of the shift-aware stopping rules against the declared success criterion (Brief rev. 3, H5 ii):
coverage >= nominal - 0.05 at >= 75% of the tolerances.

Reads results/tables/stopping_shift_a{10,20,30}.csv (analyze_stopping_shift.py) and writes
  results/tables/stopping_shift_summary.csv  per board x block x imp x rule x alpha:
      n_tol_stop         tolerances at which the rule stops within k <= 30 (point estimate)
      cover_ok_stop      share of those at which realised coverage >= 1 - alpha - 0.05
      cover_ok_all       share of ALL tolerances at which the rule stops AND covers (abstention counted as a miss: strictest reading)
      n_tol_feasible     tolerances at which the test-block oracle (hindsight_cov_k) reaches coverage >= 1 - alpha with some k <= 30;
      stop_share_feasible / cover_ok_feasible   share of those at which the rule stops / stops and covers
      pass_stop, pass_all   the criterion (>= 0.75) under each reading;  mean_cov_stop = mean realised coverage over stopping tolerances
      min_cov_stop       worst realised coverage over the stopping tolerances
  results/tables/stopping_shift_pooled.csv   the same by rule only, pooled over the boards listed (MTEB eng/wide, OLB boards with N >= 57)
  results/figtab/stopping_shift.csv           the full long table (all alphas) for the figures
Tolerance sets: PAPER = tau2 {0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.075} (Fig 5 of the main text), RMSE = tau2 = RMSE_z^2 for RMSE_z in {0.3, 0.4, 0.5}.
usage: python3 src/summarize_stopping_shift.py
"""
import numpy as np, pandas as pd

PAPER = [0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.075]
RMSE = [0.09, 0.16, 0.25]
SETS = {"paper": PAPER, "rmse": RMSE}
SLACK = 0.05

d = pd.concat([pd.read_csv(f"results/tables/stopping_shift_a{a}.csv") for a in (10, 20, 30)], ignore_index=True)
d.to_csv("results/figtab/stopping_shift.csv", index=False)
rows = []
for (b, blk, imp, rule, al), g in d.groupby(["board", "block", "imp", "rule", "alpha"]):
    for sn, ts in SETS.items():
        h = g[g.tau2.round(4).isin(ts)]
        nt = len(h)
        s = h[h.stop == 1]
        ok = s.coverage >= 1 - al - SLACK
        fe = h[h.hindsight_cov_k.notna()]                      # tolerances an oracle could meet at coverage >= 1 - alpha with some k <= 30
        fs = fe[fe.stop == 1]
        rows.append(dict(board=b, block=blk, imp=imp, rule=rule, alpha=al, tol_set=sn, n_tol=nt, n_tol_stop=len(s),
                         cover_ok_stop=ok.mean() if len(s) else np.nan, cover_ok_all=ok.sum() / nt,
                         pass_stop=bool(len(s) and ok.mean() >= 0.75), pass_all=bool(ok.sum() / nt >= 0.75),
                         mean_cov_stop=s.coverage.mean() if len(s) else np.nan, min_cov_stop=s.coverage.min() if len(s) else np.nan,
                         mean_stop_rate=h.stop_rate_boot.mean(), n_tol_feasible=len(fe), stop_share_feasible=len(fs) / max(len(fe), 1),
                         cover_ok_feasible=(fs.coverage >= 1 - al - SLACK).sum() / max(len(fe), 1), n_test=int(g.n_test.iloc[0])))
S = pd.DataFrame(rows)
S.to_csv("results/tables/stopping_shift_summary.csv", index=False)
big = S[S.board.isin(["mteb_eng", "mteb_wide", "olb_mmlu57", "olb_all62"])]
P = (big.groupby(["block", "imp", "rule", "alpha", "tol_set"])
        .agg(n_boards=("board", "size"), boards_pass_stop=("pass_stop", "sum"), boards_pass_all=("pass_all", "sum"),
             mean_cover_ok_stop=("cover_ok_stop", "mean"), mean_cover_ok_all=("cover_ok_all", "mean"),
             mean_cov_stop=("mean_cov_stop", "mean"), mean_stop_rate=("mean_stop_rate", "mean")).reset_index())
P.to_csv("results/tables/stopping_shift_pooled.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
x = S[(S.alpha == 0.2) & (S.tol_set == "paper") & S.board.isin(["mteb_eng", "mteb_wide"])]
print(x.pivot_table(index=["board", "block", "imp"], columns="rule", values="cover_ok_stop").round(2).to_string())
print(x.pivot_table(index=["board", "block", "imp"], columns="rule", values="n_tol_stop").to_string())
print(x.pivot_table(index=["board", "block", "imp"], columns="rule", values="mean_cov_stop").round(2).to_string())
