"""Appendix table (C0): agreement with the reference package (`benchpred`: RandomSampling, AIPWPred, AnchorPointsWeightedPred).

Input: results/crosscheck_benchpred_pooled.csv (25_crosscheck_summary.py): per regime x n, the geometric mean over benchmarks of the
ratio of the package's pooled RMSE to the RMSE of the corresponding cell of our grid (same splits and target models), with a bootstrap
interval over benchmarks and the number of benchmarks. A ratio above 1 means the package's version has the larger error.
Columns: package random mean / our srs|mean; package AIPWPred / our srs|diff_lr, / our srs|ridge predictor, / the random mean;
package anchor-weighted / our anchor-style estimator (k-means/PCA).
usage: python3 figures/tab_crosscheck.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("crosscheck_benchpred_pooled.csv", rdir)
d = d[d.bench == "ALL"]
COLS = [("random_mean", "srs|mean", "ratio_package_over_ours", "\\shortstack{random mean\\\\vs ours}"),
        ("aipw_ridge10", "srs|diff_lr", "ratio_package_over_ours", "\\shortstack{AIPW ridge\\\\vs same-sample LR}"),
        ("aipw_ridge10", "srs|ridge", "ratio_package_over_ours", "\\shortstack{AIPW ridge\\\\vs ridge predictor}"),
        ("aipw_ridge10", "srs|mean", "ratio_package_over_ours", "\\shortstack{AIPW ridge\\\\vs random mean}"),
        ("anchor_weighted", "anchor_det|anchor_w", "ratio_package_over_ours", "\\shortstack{anchor-weighted\\\\vs anchor-style}")]
rows = []
for regime in ("iid", "frontier", "family"):
    for n in (50, 200):
        cells, ks = [], set()
        for pm, ours, q, _ in COLS:
            g = d[(d.regime == regime) & (d.n == n) & (d.package_method == pm) & (d.ours == ours) & (d.quantity == q)]
            if g.empty:
                cells.append("--"); continue
            r = g.iloc[0]; ks.add(int(r.k_bench))
            cells.append(f"{r.geo_mean_ratio:.2f} [{r.lo:.2f}, {r.hi:.2f}]")
        rows.append(f"{regime if n == 50 else ''} & {n} & " + " & ".join(cells) + " \\\\")
    rows.append("\\addlinespace")
tex = ["\\footnotesize", "\\setlength{\\tabcolsep}{2pt}", "\\begin{tabular}{@{}lr" + "c" * len(COLS) + "@{}}", "\\toprule",
       "Regime & $n$ & " + " & ".join(c[3] for c in COLS) + " \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(out, "tab_crosscheck.tex"), "w").write("\n".join(tex) + "\n")
print("wrote tab_crosscheck.tex")
