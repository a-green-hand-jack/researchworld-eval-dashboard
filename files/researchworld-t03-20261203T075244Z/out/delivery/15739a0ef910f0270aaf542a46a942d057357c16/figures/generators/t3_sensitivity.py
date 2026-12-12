"""T3: sensitivity of the verdicts to the pre-set thresholds (appendix).
Reads results/sensitivity_summary.csv (experiment-repo, code/scripts/sensitivity.py): per variant, verdicts changed of the
per-model cells, cells sufficient, series (dataset, model, estimator) reaching a sufficient budget, series whose smallest
sufficient budget moved, median new/pre-set ratio of that budget. Usage: python t3_sensitivity.py RESULTS_DIR OUTFILE"""
import sys
import pandas as pd

res, out = sys.argv[1], sys.argv[2]
df = pd.read_csv(f"{res}/sensitivity_summary.csv").set_index("variant")
LAB = [("base", "pre-set rule"),
       ("rank0.8", "rank threshold 0.8"), ("rank0.95", "rank threshold 0.95"),
       ("mag0.05", "magnitude threshold 0.05"), ("mag0.20", "magnitude threshold 0.20"),
       ("top1", "top-1 instead of top-3"), ("cut90_70", "verdict cut-offs 90/70"),
       ("strict", "strict (rank 0.95, mag.\ 0.05)"), ("lenient", "lenient (0.8, 0.20, 90/70)")]
n_cells, n_series = int(df.n_cells.iloc[0]), int(df.n_series.iloc[0])
rows = []
for k, lab in LAB:
    r = df.loc[k]
    ratio = "--" if k == "base" else f"{r.median_boundary_ratio:.2f}"
    rows.append(f"{lab} & {int(r.n_changed)} & {int(r.n_sufficient)} & {int(r.n_series_boundary_reached)} & {int(r.n_series_boundary_moved)} & {ratio} \\\\")
    if k == "base":
        rows.append(r"\midrule")
head = [r"\begin{tabular}{lrrrrr}", r"\toprule",
        f" & changed & sufficient & reached & moved & median \\\\",
        f" & (of {n_cells}) & (of {n_cells}) & (of {n_series}) & (of {n_series}) & ratio \\\\", r"\midrule"]
open(out, "w").write("\n".join(head + rows + [r"\bottomrule", r"\end{tabular}"]) + "\n")
