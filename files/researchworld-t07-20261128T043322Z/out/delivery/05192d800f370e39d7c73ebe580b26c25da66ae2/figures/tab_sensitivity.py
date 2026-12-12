"""Appendix table (secondary sensitivity): change of the RMSE ratio when a setting is changed, on five benchmarks.

Input: results/sensitivity_summary.csv (17_sensitivity.py): for each alternative setting (tag d1, d4: low-rank dimension 1 and 4 instead of the
pre-specified 2; inneriid: inner tuning folds drawn iid instead of shift-matched), regime, design|estimator, the geometric mean over the cells
of (RMSE ratio with the alternative setting) / (RMSE ratio with the pre-specified one), same cells, five benchmarks. 1.00 = unchanged.
Secondary, outside the Holm family. Rows: the Neyman-design family and Neyman HT, then source-fitted predictors and the random mean under srs.
usage: python3 figures/tab_sensitivity.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("sensitivity_summary.csv", rdir)
ROWS = [("neyman", "diff_src", "diff-src (named primary)"), ("neyman", "diff_lr", "same-sample LR"), ("neyman", "dsplit_lr", "split-sample LR"),
        ("neyman", "ht", "HT, Neyman"), ("srs", "ridge", "ridge predictor"), ("srs", "knn", "kNN predictor"),
        ("srs", "pirt_lr", "p-IRT-style"), ("srs", "mean", "random mean")]
TAGS = [("d1", "rank $d=1$"), ("d4", "rank $d=4$"), ("inneriid", "iid inner folds")]
REG = ("iid", "frontier", "family")
head = " & " + " & ".join(f"\\multicolumn{{3}}{{c}}{{{t[1]}}}" for t in TAGS) + " \\\\"
cm = "".join(f"\\cmidrule(lr){{{2 + 3 * i}-{4 + 3 * i}}}" for i in range(len(TAGS)))
sub = "Estimator & " + " & ".join(r for _ in TAGS for r in ("iid", "front.", "fam.")) + " \\\\"
rows = []
for sel, est, name in ROWS:
    cells = []
    for tag, _ in TAGS:
        for rg in REG:
            g = d[(d.tag == tag) & (d.regime == rg) & (d.selection == sel) & (d.estimator == est)]
            cells.append("--" if g.empty else f"{g.iloc[0].geo_mean_change:.2f}")
    rows.append(f"{name} & " + " & ".join(cells) + " \\\\")
tex = ["\\footnotesize", "\\setlength{\\tabcolsep}{3.5pt}", "\\begin{tabular}{@{}l" + "ccc" * len(TAGS) + "@{}}", "\\toprule", head, cm, sub, "\\midrule"] + rows + ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(out, "tab_sensitivity.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_sensitivity.tex")
