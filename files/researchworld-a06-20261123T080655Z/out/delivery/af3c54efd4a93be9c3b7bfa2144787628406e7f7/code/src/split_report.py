"""C7: budget split between searching and reporting. R1 spends a share f of the n search questions on a hold-out (the search sees (1-f) n);
R3b uses all n questions for both. Reads the `{synth,real}_split_f{f}_reps.parquet` grids (R1 hold-out share 0.1/0.2/0.5) and the main
grids (share 0.3) of --results and writes split_summary.csv: per world, share, n, K: delivered fresh accuracy of the configuration the reporter
reports (R1: chosen on (1-f) n questions; R3b/R0: chosen on n), coverage / width / RMSE of R1 and R3b against their own target.
Real arm: cov and RMSE are the offset-corrected *_shift versions, SEs from the shared working pool.
  python split_report.py --results results --out results"""
import argparse, os, numpy as np, pandas as pd
from summarize import summarise

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); ap.add_argument("--out", default="results")
ap.add_argument("--work", default="/hutian/work/results", help="where the split grids were written (copied to --results/split/)")
a = ap.parse_args()
sd = f"{a.results}/split"
rows = []
for world, main in (("synth", "synth_cal_main"), ("real", "real_main")):
    for f in (0.1, 0.2, 0.3, 0.5):
        p = f"{sd}/{world}_split_f{f}_reps.parquet" if f != 0.3 else f"{a.results}/{main}_reps.parquet"
        d = pd.read_parquet(p)
        d = d[(d.opt == "random") & d.n.isin([100, 200, 500]) & d.K.isin([10, 50])]
        s = summarise(d, clustered=(world == "real"), keys=("world", "opt", "n", "K"))
        cv = "_cov_adj_shift" if world == "real" else "_cov"; sh = "_shift" if world == "real" else ""
        for _, r in s.iterrows():
            rows.append(dict(arm=world, holdout_share=f, n=int(r.n), K=int(r.K), reps=int(r.reps),
                             theta_search_all=r.theta_mean, theta_R1=r.theta_mean - r.R1_search_loss, R1_search_loss=r.R1_search_loss,
                             R1_cov=r[f"R1{cv}"], R1_cov_se=r[f"R1{cv}_se"], R1_width=r.R1_width, R1_rmse=r[f"R1_rmse{sh}"],
                             R3b_cov=r[f"R3b{cv}"], R3b_cov_se=r[f"R3b{cv}_se"], R3b_width=r.R3b_width, R3b_rmse=r[f"R3b_rmse{sh}"],
                             R0_cov=r[f"R0{cv}"], R0_width=r.R0_width))
out = pd.DataFrame(rows).sort_values(["arm", "n", "K", "holdout_share"])
out.to_csv(f"{a.out}/split_summary.csv", index=False)
pd.set_option("display.width", 250)
print(out.round(3).to_string(index=False))
