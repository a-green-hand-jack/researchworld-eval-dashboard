"""Scaling-law check across the exploratory driver sweeps (K_eff, tau): joins scaling_check.csv with the prediction that
ignores correlation between configs (K_eff := K) and standardised differences.
  python scaling_report.py --results results   ->  results/scaling_sweeps.csv"""
import argparse, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe import theory

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); a = ap.parse_args()
s = pd.read_csv(f"{a.results}/scaling_check.csv")
s = s[s.tag.str.startswith(("synth_keff", "synth_tau", "real_spread", "synth_cal_main", "real_main"))].copy()
cs = pd.read_csv(f"{a.results}/cells_summary.csv")
cs = cs[cs.opt == "random"][["tag", "world", "n", "K", "G_rest", "G_rest_se"]].dropna()
s = s.merge(cs, on=["tag", "world", "n", "K"], how="left")
real = s.G_rest.notna()     # real arm: compare with optimism against the rest of the working pool (no pool offset)
s.loc[real, "G_obs"], s.loc[real, "G_se"] = s.loc[real, "G_rest"], s.loc[real, "G_rest_se"]
s = s.drop(columns=["G_rest", "G_rest_se"])
s["G_iid"] = [theory.G_pred(r.n, r.K, r.tau ** 2, r.sigma_d ** 2) for r in s.itertuples()]
for c, p in (("z_closed", "G_pred"), ("z_plugin", "G_plugin"), ("z_iid", "G_iid")):
    s[c] = (s.G_obs - s[p]) / s.G_se
s["K_eff_over_K"] = s.K_eff / s.K
s.to_csv(f"{a.results}/scaling_sweeps.csv", index=False)
g = s.groupby("tag").agg(cells=("n", "size"), tau_pp=("tau", lambda x: 100 * x.iloc[0]), min_Keff_over_K=("K_eff_over_K", "min"),
                         max_abs_z_closed=("z_closed", lambda x: x.abs().max()), cells_gt2_closed=("z_closed", lambda x: (x.abs() > 2).sum()),
                         max_abs_z_plugin=("z_plugin", lambda x: x.abs().max()), cells_gt2_plugin=("z_plugin", lambda x: (x.abs() > 2).sum()),
                         rmse_closed_pp=("G_obs", lambda x: 0), max_abs_z_iid=("z_iid", lambda x: x.abs().max()))
g["rmse_closed_pp"] = [100 * np.sqrt(((d.G_obs - d.G_pred) ** 2).mean()) for _, d in s.groupby("tag")]
g["rmse_iidK_pp"] = [100 * np.sqrt(((d.G_obs - d.G_iid) ** 2).mean()) for _, d in s.groupby("tag")]
pd.set_option("display.width", 250); print(g.round(2).to_string())
g.round(3).to_csv(f"{a.results}/scaling_sweeps_summary.csv")
