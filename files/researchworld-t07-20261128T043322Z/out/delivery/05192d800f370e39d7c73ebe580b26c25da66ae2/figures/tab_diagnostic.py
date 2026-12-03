"""Appendix table for Fig. 8 (C7, exploratory): rank correlation of the a-priori diagnostic with the realised gain of srs|diff_lr over srs|mean.

Input: results/diagnostic_corr.csv (21_diagnostic_summary.py): Spearman between the diagnostic and the realised log RMSE ratio over cells, 95% CI from a
bootstrap resampling benchmarks, n_cells and n_bench. Rows `*_within_bench` remove each benchmark's mean realised log ratio first (association inside a
benchmark); the other rows are across all cells and mix between-benchmark differences. Regime set `all` only (iid cells alone have one cell per benchmark).
usage: python3 figures/tab_diagnostic.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("diagnostic_corr.csv", rdir)
d = d[d.regimes == "all"]
DIAG = [("vr_matched", "shift-matched diagnostic"), ("vr_iid", "iid diagnostic"), ("src_acc_sd", "source accuracy spread")]


def num(x):
    return f"{x:+.2f}".replace("-", "$-$")


def fmt(r):
    return f"{num(r.spearman)} [{num(r.ci_lo)}, {num(r.ci_hi)}]"


rows = []
for n in (50, 200):
    for k, (key, name) in enumerate(DIAG):
        a = d[(d.n == n) & (d.diagnostic == key)].iloc[0]
        w = d[(d.n == n) & (d.diagnostic == key + "_within_bench")].iloc[0]
        rows.append(f"{n if k == 0 else ''} & {name} & {fmt(a)} & {fmt(w)} & {int(a.n_cells)}/{int(a.n_bench)} \\\\")
    rows.append("\\addlinespace")
tex = ["\\footnotesize", "\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}rlccc@{}}", "\\toprule",
       "$n$ & Diagnostic & \\multicolumn{2}{c}{Spearman} & Cells/ \\\\", "\\cmidrule(lr){3-4}", " & & across cells & within benchmark & bench. \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(out, "tab_diagnostic.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_diagnostic.tex")
