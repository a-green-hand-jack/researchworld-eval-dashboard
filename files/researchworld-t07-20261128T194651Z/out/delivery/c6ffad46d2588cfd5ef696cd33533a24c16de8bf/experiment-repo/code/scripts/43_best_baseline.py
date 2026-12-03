"""Best existing baseline per (benchmark, protocol, split, n), chosen by the source-only inner CV of 17_inner_cv.py (smallest inner RMSE
among anchor, irt_anchor, metabench, strat_prop, strat_neyman).  Test models are not used.
  python -I code/scripts/43_best_baseline.py IC_DIR... OUTDIR
Reads every IC_DIR/*.csv; writes OUTDIR/best_baseline.parquet (chosen method per cell: benchmark, protocol, split_id, n, method,
source_cv_rmse, runner_up, runner_up_rmse) and OUTDIR/best_baseline_all.parquet (all candidates, `chosen` flag)."""
import sys, glob
import pandas as pd
PROTO = {"extrap": "topk", "interp_family": "family", "interp_family2": "family2", "bp_extrap": "bp_extrap", "bp_interp": "random"}
*dirs, out = sys.argv[1:]
df = pd.concat([pd.read_csv(f) for d in dirs for f in sorted(glob.glob(f"{d}/*.csv"))], ignore_index=True)
df["protocol"] = df.protocol.map(PROTO)
df = df.rename(columns={"split": "split_id", "inner_rmse": "source_cv_rmse"})
rows = []
for k, g in df.groupby(["benchmark", "protocol", "split_id", "n"]):
    g = g.sort_values("source_cv_rmse").reset_index(drop=True)
    rows.append(dict(zip(["benchmark", "protocol", "split_id", "n"], k), method=g.method[0], source_cv_rmse=g.source_cv_rmse[0],
                     runner_up=g.method[1], runner_up_rmse=g.source_cv_rmse[1], n_candidates=len(g), inner_T=int(g.inner_T[0]), inner_Ms=int(g.inner_Ms[0])))
best = pd.DataFrame(rows)
best.to_parquet(f"{out}/best_baseline.parquet", index=False)
df = df.merge(best[["benchmark", "protocol", "split_id", "n", "method"]].rename(columns={"method": "chosen_method"}), on=["benchmark", "protocol", "split_id", "n"])
df["chosen"] = df.method == df.chosen_method
df.drop(columns="chosen_method").to_parquet(f"{out}/best_baseline_all.parquet", index=False)
print(best.groupby(["protocol", "method"]).size().unstack(fill_value=0))
