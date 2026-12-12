"""Summary of the fixed-rank sensitivity on the OLB G hold-out (experiment-repo#9 item 2; protocol of 39_rank_sens.sh / PREREG Deviation 4j with ranks 4, 8, 12, 24 and 20 of the 50 shared splits):
for each fixed rank and for the main inner-CV-rank run (50 splits), the floor RMSE, S6+P5 RMSE and excess over the floor at k in KS, and k*(epsilon) on the fixed subset (all 4,507 models) with its bootstrap bounds,
with the margins in raw points (`eps_*`: the margin itself; `delta_floor` and `2delta_floor` are 0.25 and 0.5 of the mean per-benchmark floor RMSE of that run, so are in 'floor units' by construction) and as a fraction of that run's floor RMSE.
usage: python 46_olb_rank_sens_summary.py <results_dir> (contains olb/ and sens_rank_olb/rank*/)"""
import os, sys, pandas as pd
R = sys.argv[1]; KS = [1, 2, 3, 5, 8, 13]; rows = []
for lab, d in [("4", "sens_rank_olb/rank4"), ("8", "sens_rank_olb/rank8"), ("12", "sens_rank_olb/rank12"), ("24", "sens_rank_olb/rank24"), ("inner-CV", "olb")]:
    c = pd.read_csv(os.path.join(R, d, "ct_curves.csv")); ks = pd.read_csv(os.path.join(R, d, "ct_kstar.csv"))
    c = c[(c.split == "G") & (c.subset == "fixed") & (c.method == "S6+P5")]; ks = ks[(ks.split == "G") & (ks.subset == "fixed")]
    fl = float(c.floor_raw.iloc[0]); r = dict(rank=lab, n_splits=float(c.n_splits_mean.iloc[0]), floor_rmse=fl)
    for k in KS:
        x = c[c.k == k].iloc[0]; r[f"rmse_k{k}"] = x.rmse_raw; r[f"excess_k{k}"] = x.excess_raw; r[f"excess_k{k}_lo"] = x.excess_lo; r[f"excess_k{k}_hi"] = x.excess_hi; r[f"excess_over_floor_k{k}"] = x.excess_raw / fl
    for e in ["delta_floor", "2delta_floor", "frac_0.25", "eps_1.0", "eps_2.0"]:
        x = ks[ks.epsilon_name == e].iloc[0]; r[f"margin_{e}"] = x.epsilon; r[f"kstar_{e}"] = x.k_emp; r[f"kstar_{e}_lo"] = x.k_emp_lo; r[f"kstar_{e}_hi"] = x.k_emp_hi; r[f"kpred_{e}"] = x.k_pred
    rows.append(r)
df = pd.DataFrame(rows).round(3); df.to_csv(os.path.join(R, "sens_rank_olb", "summary_by_rank.csv"), index=False)
print(df.T.to_string())
