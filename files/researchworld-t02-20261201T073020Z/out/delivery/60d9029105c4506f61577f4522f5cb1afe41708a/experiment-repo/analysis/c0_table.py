"""C0 (Nanda reproduction) per-run table from tables/runs.csv (phase c0). usage: python -m analysis.c0_table tables/runs.csv OUT.csv"""
import sys, pandas as pd
r = pd.read_csv(sys.argv[1]); r = r[r.phase == "c0"].copy()
r["grokked"] = r.t_val95.notna()
cols = ["run_id", "p", "d_model", "n_train", "train_frac", "lr", "wd", "seed", "step_budget", "ended_step", "t_train99", "t_val95",
        "grokked", "max_val_acc", "final_val_acc", "final_train_acc", "final_wnorm"]
r[cols].sort_values(["wd", "seed"]).to_csv(sys.argv[2], index=False)
print(r.groupby("wd").agg(n=("seed", "size"), grokked=("grokked", "sum"), max_val=("max_val_acc", "max")))
