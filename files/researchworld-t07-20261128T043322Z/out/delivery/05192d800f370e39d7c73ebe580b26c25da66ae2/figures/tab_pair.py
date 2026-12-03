"""Appendix table (C6 secondary): the one-source-column estimators pair-fix and pair-nn against the reference estimators, at one budget.

Inputs: results/pair_estimators.csv (pooled RMSE ratio to the random mean with 95% interval, benchmarks below 1, median relative bias as a
share of the random RMSE) and results/pair_estimators_accuracy.csv (pooled pairwise accuracy by true-gap bin; kind ts = a target against the
sources, whose scores are exact; tt = among the targets). Neyman design for every row except the random mean (random subsets).
usage: python3 figures/tab_pair.py [RESULTS_DIR] [OUT_DIR] [n]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[3]) if len(sys.argv) > 3 else 50
pe = load.read("pair_estimators.csv", rdir)
pa = load.read("pair_estimators_accuracy.csv", rdir)
pe, pa = pe[pe.n == N], pa[pa.n == N]
ROWS = [("srs", "mean", "random mean"), ("neyman", "ht", "stratified HT"), ("neyman", "diff_src", "diff-src"),
        ("neyman", "diff_lr", "diff-lr"), ("neyman", "pair_fix", "pair-fix"), ("neyman", "pair_nn", "pair-nn")]
ACC = [("ts", ".02-.05"), ("ts", ".05-.10"), ("tt", ".02-.05")]


def sgn(x):
    if round(x, 2) == 0:
        return ".00"
    return f"{x:+.2f}".replace("-", "$-$").replace("0.", ".")


rows = []
for regime in ("iid", "frontier", "family"):
    rows.append(f"\\emph{{{regime}}} & & & & & & \\\\")
    for sel, est, name in ROWS:
        d = pe[(pe.regime == regime) & (pe.selection == sel) & (pe.estimator == est)]
        if d.empty:
            continue
        d = d.iloc[0]
        ratio = "1" if est == "mean" else f"{d.pooled_ratio:.2f} [{d.lo:.2f},\\,{d.hi:.2f}]"
        won = "" if est == "mean" else f"{int(d.wins)}/{int(d.k_bench)}"
        acc = []
        for kind, b in ACC:
            a = pa[(pa.regime == regime) & (pa.method == f"{sel}|{est}") & (pa.kind == kind) & (pa.gap_bin == b)]
            acc.append(f"{a.iloc[0].accuracy:.3f}".lstrip("0") if len(a) else "")
        rows.append(f"\\quad {name} & {ratio} & {won} & {sgn(d.bias_rel_median)} & " + " & ".join(acc) + " \\\\")
    rows.append("\\addlinespace")
tex = ["{\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}lcccccc@{}}", "\\toprule",
       " & RMSE ratio & Won & Bias & \\multicolumn{2}{c}{Pair acc., sources} & Pair acc., targets \\\\",
       "\\cmidrule(lr){5-6}\\cmidrule(l){7-7}",
       " & [95\\% CI] & & (rel.) & .02--.05 & .05--.10 & .02--.05 \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}}"]
open(os.path.join(out, "tab_pair.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_pair.tex")
