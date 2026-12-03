"""Appendix table (C5): coverage of the nominal 95% intervals of the design-based estimators.

Input: results/coverage_table.csv (22_paired_contrasts.py): per regime x n x selection|estimator, over benchmarks: mean coverage, worst benchmark, number of
benchmarks below 0.90, mean half-width. Coverage is over the draws of the subset for each target model, averaged over the target models of a benchmark.
Rows: the Neyman design with its interval-carrying estimators (diff-src, same-sample LR, HT), and the plain stratified mean (strat|ht).
usage: python3 figures/tab_coverage.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, style

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("coverage_table.csv", rdir)
M = [("neyman|diff_src", "diff-src"), ("neyman|diff_lr", "same-sample LR"), ("strat|ht", "stratified mean"), ("neyman|ht", "HT, Neyman")]
rows = []
for regime in ("iid", "frontier", "family"):
    for n in (50, 200):
        for j, (m, name) in enumerate(M):
            g = d[(d.regime == regime) & (d.n == n) & (d.method == m)]
            if g.empty:
                continue
            g = g.iloc[0]
            rows.append(f"{regime if (n == 50 and j == 0) else ''} & {n if j == 0 else ''} & {name} & {g.coverage_mean:.3f} & {g.coverage_worst:.3f} ({style.BENCH_LABEL.get(g.worst_bench, g.worst_bench)}) & {int(g.n_below_090)}/{int(g.k_bench)} \\\\")
    rows.append("\\addlinespace")
tex = ["\\footnotesize", "\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}lrlccc@{}}", "\\toprule",
       "Regime & $n$ & Estimator & Mean coverage & Worst benchmark & Below 0.90 \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(out, "tab_coverage.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_coverage.tex")
