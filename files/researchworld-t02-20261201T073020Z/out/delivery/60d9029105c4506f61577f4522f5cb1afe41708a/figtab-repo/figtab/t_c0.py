"""T1: the C0 reference runs, one row per run, from experiment-repo's c0_runs.csv (all runs, none dropped).
'-' = the event was not reached before the run ended at 'ended' (steps).
usage: python -I figtab/t_c0.py C0_RUNS_CSV OUT_TEX"""
import sys
import numpy as np, pandas as pd

df = pd.read_csv(sys.argv[1]).sort_values(["wd", "seed"], ascending=[False, True])
f = lambda x: "-" if not np.isfinite(x) else f"{int(x)}"
rows = [r"\begin{tabular}{rrrrrrr}", r"\hline",
        r"weight decay & seed & $t_{\rm train99}$ & $t_{\rm val95}$ & ended & max held-out acc. & final weight norm \\", r"\hline"]
for _, r in df.iterrows():
    rows.append(f"{r.wd:g} & {int(r.seed)} & {f(r.t_train99)} & {f(r.t_val95)} & {int(r.ended_step)} & {r.max_val_acc:.3f} & {r.final_wnorm:.1f} \\\\")
rows += [r"\hline", r"\end{tabular}"]
open(sys.argv[2], "w").write("\n".join(rows) + "\n")
