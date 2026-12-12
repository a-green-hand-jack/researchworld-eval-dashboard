"""Appendix table: measured step time per (p, d) from experiment-repo's steptime.csv.
usage: python -I figtab/t_steptime.py STEPTIME_CSV OUT_TEX"""
import sys
import pandas as pd

df = pd.read_csv(sys.argv[1]).sort_values(["p", "d"])
rows = [r"\begin{tabular}{rrrrrr}", r"\hline",
        r"$p$ & $d$ & parameters & $n$ & train ms/step & load1 \\", r"\hline"]
for _, r in df.iterrows():
    rows.append(f"{int(r.p)} & {int(r.d)} & {int(r.params)} & {int(r.n)} & {r.train_wall_ms_per_model_step:.2f} & {r.load1:.0f} \\\\")
rows += [r"\hline", r"\end{tabular}"]
open(sys.argv[2], "w").write("\n".join(rows) + "\n")
