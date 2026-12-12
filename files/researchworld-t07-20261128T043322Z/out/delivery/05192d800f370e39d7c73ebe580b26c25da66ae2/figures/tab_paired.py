"""Table (C4): paired contrasts between designs and estimators, RMSE ratio A/B with 95% interval, pooled over benchmarks.

Input: results/paired_contrasts.csv (22_paired_contrasts.py), rows bench == POOLED_all: per benchmark the pooled RMSE of A over that of B on the same
splits, draws and targets, family-clustered paired bootstrap; across benchmarks a random-effects mean of the log ratios. Ratio < 1: A has the lower error.
Columns: Neyman design with the sample-mean-free HT estimator vs the difference estimator (what the control variate adds); same-sample low-rank vs
source-mean difference estimator (what a better f adds); stratified HT vs Neyman difference estimator (what the design alone gives).
usage: python3 figures/tab_paired.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("paired_contrasts.csv", rdir)
d = d[d.bench == "POOLED_all"]
CON = [("neyman|ht", "neyman|diff_src", "HT vs diff-src"), ("neyman|diff_lr", "neyman|diff_src", "same-sample LR vs diff-src"),
       ("strat|ht", "neyman|diff_src", "stratified HT vs diff-src")]
rows = []
for regime in ("iid", "frontier", "family"):
    for i, n in enumerate((50, 200)):
        cells, k = [], None
        for num, den, _ in CON:
            g = d[(d.regime == regime) & (d.n == n) & (d.num == num) & (d.den == den)]
            if g.empty:
                cells.append("--"); continue
            g = g.iloc[0]; k = int(g.k_bench)
            cells.append(f"{g.ratio:.3f} [{g.lo:.3f}, {g.hi:.3f}]")
        if k is None:
            continue
        rows.append(f"{regime if i == 0 else ''} & {n} & " + " & ".join(cells) + f" & {k} \\\\")
    rows.append("\\addlinespace")
tex = ["\\footnotesize", "\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}lrcccr@{}}", "\\toprule",
       "Regime & $n$ & " + " & ".join(c for _, _, c in CON) + " & Bench. \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(out, "tab_paired.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_paired.tex")
