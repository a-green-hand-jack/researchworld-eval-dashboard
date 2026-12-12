"""Appendix table for Fig. 4 (C3): does the per-model gain over the random mean depend on how far the target is from the sources?

Input: results/dose_response.csv (15_dose_response.py). Entry = Spearman correlation of the per-model log RMSE ratio to srs|mean
(negative gain = better than random) with x, x = distance to the nearest source (shift_dist) or target score minus best source score
(above_src_max); mean over benchmarks of the per-benchmark Spearman (bench == ALL row), then the number of benchmarks with a positive
per-benchmark correlation over benchmarks run. The 95% interval (bootstrap over benchmarks) is printed only when at least 8 benchmarks
contribute (k_bench >= 8). Per-benchmark intervals (family-clustered bootstrap) are in the file, not in the table.
usage: python3 figures/tab_doseresponse.py [RESULTS_DIR] [OUT_DIR] [n]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, style

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[3]) if len(sys.argv) > 3 else 50
d = load.read("dose_response.csv", rdir)
d = d[d.n == N]
BUNDLES = [("neyman", "diff_src", "diff-src [Neyman]"), ("srs", "pred_lr", "low-rank prediction only"), ("srs", "ridge", "ridge on source answers")]
XS = [("shift_dist", "distance to nearest source"), ("above_src_max", "score above best source")]


def num(x):
    return f"{x:+.2f}".replace("-", "$-$")


rows = []
for regime in ("iid", "frontier", "family"):
    for sel, est, name in BUNDLES:
        m = f"{sel}|{est}"
        g = d[(d.regime == regime) & (d.method == m)]
        cells, ints, ks = [], [], []
        for x, _ in XS:
            a = g[(g.bench == "ALL") & (g.x == x)]
            if a.empty:
                cells.append("--"); ints.append(""); ks.append("")
                continue
            a = a.iloc[0]
            pb = g[(g.bench != "ALL") & (g.x == x)]
            cells.append(num(a.rho))
            ints.append(f"[{num(a.ci_lo)}, {num(a.ci_hi)}]" if a.k_bench >= 8 else "")
            ks.append(f"{int((pb.rho > 0).sum())}/{len(pb)}")
        if all(c == "--" for c in cells):
            continue
        first = regime if (sel, est) == (BUNDLES[0][0], BUNDLES[0][1]) else ""
        rows.append(f"{first} & {name} & " + " & ".join(f"{c} & {k}" for c, k in zip(cells, ks)) + " \\\\")
        if any(ints):
            rows.append(" & & " + " & ".join(f"{i} & " for i in ints) + " \\\\")
    rows.append("\\addlinespace")
tex = ["{\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}llcccc@{}}", "\\toprule",
       "Regime & Method & \\multicolumn{2}{c}{" + XS[0][1] + "} & \\multicolumn{2}{c}{" + XS[1][1] + "} \\\\",
       "\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}", " & & Spearman & $\\rho>0$ & Spearman & $\\rho>0$ \\\\", "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}}"]
open(os.path.join(out, "tab_doseresponse.tex"), "w").write("\n".join(tex) + "\n")
