"""Table A3 (appendix): the reporting methods under coordinate-ascent (hill-climbing) search at N = 100, post-freeze supplement.

usage: tabA3_adaptive.py ADAPTIVE_METHODS_BYK.csv ADAPTIVE_GAP.csv OUT.tex
Reads results/adaptive/methods_byK.csv (rows N = 100, regime random, search cd: coverage of the nominal 95% interval against the
truth-noise-adjusted truth `cover_ntv`, raw `cover` beside it; bias and width in accuracy points; 7 pools of configurations, 600
replicates per cell, 4200 per row) and results/adaptive/gap.csv (naive gap of the reported score, points). K is the evaluation budget;
the search stops at a local optimum, so the mean number of configurations visited is smaller (K_visited). The conditional
methods R6c/R6h are omitted (degenerate in this near-tied pool, see Table 2).
"""
import re
import sys
import pandas as pd

mpath, gpath, out = sys.argv[1:4]
N = 100
KS = (5, 10, 20)
ROWS = [("R0", "R0 naive"), ("R1", "R1 reserve only ($m=0.2N$)"), ("R2", "R2 cross-fit"), ("R2c", "R2 cross-fit, corrected"),
        ("R3", "R3 selection bootstrap"), ("R3m", "R3 $m$-out-of-$n$"), ("R4cf", "R4 log correction"), ("R4cck", "R4 max-$t$"),
        ("R4cp", "R4 C--P ($\\alpha/K$)"), ("R5", "R5 empirical Bayes"), ("R5p", "R5p paired residuals\\,$\\dagger$"),
        ("R7lad", "R7 Ladder"), ("Hyb", "Hybrid: plain + reserve"), ("HybCF", "Hybrid: log corr. + reserve")]
m = pd.read_csv(mpath)
m = m[(m.search == "cd") & (m.regime == "random") & (m.N == N) & (m.split == "confirm")]
g = pd.read_csv(gpath)
g = g[g.N == N].set_index("K")
lines = ["\\scriptsize", "\\setlength{\\tabcolsep}{3.2pt}", "\\begin{tabular}{@{}lrrrrrrrr@{}}", "\\toprule",
         " & \\multicolumn{2}{c}{$K=5$} & \\multicolumn{2}{c}{$K=10$} & \\multicolumn{2}{c}{$K=20$} & \\multicolumn{2}{c}{$K=20$} \\\\",
         "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9}",
         "Method & Cov. adj. & raw & Cov. adj. & raw & Cov. adj. & raw & Bias & Width \\\\", "\\midrule"]
for code, label in ROWS:
    row = [label]
    for k in KS:
        z = m[(m.method == code) & (m.K == k)]
        assert len(z) == 1, (code, k, len(z))
        z = z.iloc[0]
        row += [f"{z.cover_ntv*100:.1f}", f"{z.cover*100:.1f}"]
    row += [f"{z.bias*100:+.2f}", f"{z.width*100:.1f}"]
    lines.append(" & ".join(row) + " \\\\")
    if code in ("R4cp", "R5p"):
        lines.append("\\addlinespace[1pt]")
lines += ["\\midrule",
          "Naive gap, pt (mean visited) & \\multicolumn{2}{c}{" + f"{g.loc[5,'gap_naive_pt']:.1f} ({g.loc[5,'K_visited']:.1f})" + "} & \\multicolumn{2}{c}{"
          + f"{g.loc[10,'gap_naive_pt']:.1f} ({g.loc[10,'K_visited']:.1f})" + "} & \\multicolumn{2}{c}{"
          + f"{g.loc[20,'gap_naive_pt']:.1f} ({g.loc[20,'K_visited']:.1f})" + "} & & \\\\",
          "\\bottomrule", "\\end{tabular}", ""]
open(out, "w").write(re.sub(r"(?<=& )-(?=\d)", "$-$", "\n".join(lines)))
