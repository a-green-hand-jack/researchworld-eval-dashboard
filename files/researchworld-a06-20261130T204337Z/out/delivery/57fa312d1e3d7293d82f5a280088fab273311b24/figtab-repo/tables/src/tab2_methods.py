"""Table 2 (main text) / Table A2 (appendix, all methods): the reporting methods at item budget N = 100 on the confirmation part.

usage: tab2_methods.py METHODS.csv R5P_METHODS.csv SETUP.json OUT.tex [main|full]
main = Table 2: all methods, both searches side by side, coverage / width / RMSE / verdict (\scriptsize, 7 pt);
full = Table A2: all methods, both searches stacked, with bias and worst-cell coverage.
Reads: results/methods.csv (rows `split == confirm`, regime `random`, N = 100; K = 5-40 pooled; 16 cells, 600 replicates per cell,
3 disjoint pools of configurations; coverage of the nominal 95% interval against the truth-noise-adjusted truth `cover_ntv`, raw
`cover` beside it; bias, RMSE, width in accuracy points; `worst_cell_cover` = lowest adjusted coverage over cells; `verdict` = the
acceptance rule of the protocol, frozen before the confirmation replay), results/r5p/methods.csv (the post-freeze R5p row, marked
with a dagger and never inside a verdict) and results/setup.json (the corrected SD of the configuration accuracies, as the regime
diagnostic printed under the table).
"""
import json
import sys
import pandas as pd

mpath, rpath, spath, out = sys.argv[1:5]
mode = sys.argv[5]
r6 = json.load(open(sys.argv[6]))         # results/r6_check.json (experiment-repo): degenerate-window shares of R6, n = 100, K = 20
N = 100
MAIN_UNUSED = [("R0", "R0 naive"), ("R1", "R1 reserve only ($m=0.2N$)"), ("R3", "R3 selection bootstrap"), ("R3m", "R3 $m$-out-of-$n$"),
        ("R4cf", "R4 log correction"), ("R6h", "R6 conditional hybrid"), ("HybCF", "Hybrid: log corr. + reserve ($0.2N$)")]
FULL = [("R0", "R0 naive"), ("R1", "R1 reserve only ($m=0.2N$)"), ("R2", "R2 cross-fit"), ("R2c", "R2 cross-fit, corrected"),
        ("R3", "R3 selection bootstrap"), ("R3m", "R3 $m$-out-of-$n$"), ("R4cf", "R4 log correction"),
        ("R4cck", "R4 max-$t$"), ("R4cp", "R4 Clopper--Pearson ($\\alpha/K$)"),
        ("R5", "R5 empirical Bayes"), ("R5p", "R5p empirical Bayes, paired residuals\\,$\\dagger$"), ("R6c", "R6 conditional"),
        ("R6h", "R6 conditional hybrid"), ("R7lad", "R7 Ladder"), ("R7th", "R7 Thresholdout ($m=0.2N$)"),
        ("Hyb", "Hybrid: plain + reserve ($0.2N$)"), ("HybCF", "Hybrid: log corr. + reserve ($0.2N$)")]
SEARCH = [("random", "Random search"), ("sh", "Successive halving")]

m = pd.read_csv(mpath)
r5p = pd.read_csv(rpath)
m = m[(m.split == "confirm") & (m.regime == "random") & (m.N == N)]
r5p = r5p[(r5p.split == "confirm") & (r5p.regime == "random") & (r5p.N == N) & (r5p.method == "R5p")]
m = pd.concat([m, r5p], ignore_index=True)
setup = json.load(open(spath))
c48 = setup["reads"]["confirm_48 (items 400-1999, widened)"]
lo, hi = c48["sd_theta_ci90_pt"]

SHORT = {"R0": "R0 naive", "R1": "R1 reserve only ($m=0.2N$)", "R2": "R2 cross-fit", "R2c": "R2 cross-fit, corrected",
         "R3": "R3 selection bootstrap", "R3m": "R3 $m$-out-of-$n$", "R4cf": "R4 log correction", "R4cck": "R4 max-$t$",
         "R4cp": "R4 C--P ($\\alpha/K$)", "R5": "R5 empirical Bayes", "R5p": "R5p, paired residuals\\,$\\dagger$", "R6c": "R6 conditional\\,$\\ddagger$",
         "R6h": "R6 cond. hybrid\\,$\\ddagger$", "R7lad": "R7 Ladder", "R7th": "R7 Thresholdout", "Hyb": "Hybrid: plain + reserve",
         "HybCF": "Hybrid: log corr. + reserve"}
DEGEN = ("R6c", "R6h")      # conditional methods: width, bias and RMSE are boundary artefacts (root-finder bound, empty hybrid intervals)
pc = lambda k, q: f"{r6[k][q] * 100:.0f}"
R6NOTE = ("$\\ddagger$\\,Degenerate: ties or a non-argmax winner leave a conditioning window under 0.1 SD in "
          + pc("B_random", "window_lt_0p1_sigma") + "\\% / " + pc("B_sh", "window_lt_0p1_sigma") + "\\% of replicates (random / halving; $n=100$, $K=20$); "
          "the hybrid interval is then empty (" + pc("B_random", "R6h_empty") + "\\% / " + pc("B_sh", "R6h_empty") + "\\%, counted as misses). "
          "Width, bias and RMSE are boundary artefacts and omitted.")
SHORTV = {"reliable": "reliable", "not reliable": "not reliable", "undecided": "undecided", "consistent with reliable": "consistent"}
if mode == "main":
    lines = ["\\scriptsize", "\\setlength{\\tabcolsep}{2.6pt}",
             "\\begin{tabular}{@{}lrrrrlrrrrl@{}}", "\\toprule",
             " & \\multicolumn{5}{c}{Random search} & \\multicolumn{5}{c}{Successive halving} \\\\",
             "\\cmidrule(lr){2-6}\\cmidrule(lr){7-11}",
             "Method & Cov. adj. & raw & Width & RMSE & Verdict & Cov. adj. & raw & Width & RMSE & Verdict \\\\", "\\midrule"]
    for code, _ in FULL:
        row = [SHORT[code]]
        for s_, _ in SEARCH:
            z = m[(m.search == s_) & (m.method == code)]
            assert len(z) == 1, (s_, code, len(z))
            z = z.iloc[0]
            wd, rm = ("--", "--") if code in DEGEN else (f"{z.width*100:.1f}", f"{z.rmse*100:.1f}")
            row += [f"{z.cover_ntv*100:.1f}", f"{z.cover*100:.1f}", wd, rm, ("post-freeze" if code == "R5p" else SHORTV[z.verdict])]
        lines.append(" & ".join(row) + " \\\\")
        if code in ("R4cp", "R7th"):
            lines.append("\\addlinespace[1pt]")
    lines += ["\\midrule", "\\multicolumn{11}{@{}p{\\linewidth}@{}}{" + R6NOTE + "} \\\\", "\\bottomrule", "\\end{tabular}", ""]
    import re
    open(out, "w").write(re.sub(r"(?<=& )-(?=\d)", "$-$", "\n".join(lines)))
    raise SystemExit
methods = MAIN if mode == "main" else FULL
V = {"reliable": "reliable", "not reliable": "not reliable", "undecided": "undecided",
     "consistent with reliable": "consistent with reliable"}
lines = ["\\footnotesize", "\\setlength{\\tabcolsep}{3.5pt}",
         "\\begin{tabular}{@{}lrrrrrrl@{}}", "\\toprule",
         "Method & Bias & RMSE & \\multicolumn{2}{c}{Coverage (\\%)} & Width & Worst & Verdict \\\\",
         "\\cmidrule(lr){4-5}",
         " & (pt) & (pt) & adj. & raw & (pt) & cell (\\%) & \\\\", "\\midrule"]
for si, (s, sname) in enumerate(SEARCH):
    lines.append(f"\\multicolumn{{8}}{{@{{}}l}}{{\\emph{{{sname}}}}} \\\\")
    for code, label in methods:
        z = m[(m.search == s) & (m.method == code)]
        assert len(z) == 1, (s, code, len(z))
        z = z.iloc[0]
        v = "post-freeze" if code == "R5p" else V[z.verdict]
        if code in DEGEN:
            lines.append(f"{label}\\,$\\ddagger$ & -- & -- & {z.cover_ntv*100:.1f} & {z.cover*100:.1f} & -- & {z.worst_cell_cover*100:.1f} & {v} \\\\")
        else:
            lines.append(f"{label} & {z.bias*100:+.2f} & {z.rmse*100:.2f} & {z.cover_ntv*100:.1f} & {z.cover*100:.1f} & "
                         f"{z.width*100:.1f} & {z.worst_cell_cover*100:.1f} & {v} \\\\")
    if si == 0:
        lines.append("\\midrule")
lines += ["\\midrule",
          "\\multicolumn{8}{@{}p{\\linewidth}@{}}{\\emph{Regime diagnostic.} Corrected SD of the true accuracies of the 48 confirmation "
          f"configurations: {c48['sd_theta_corrected_pt']:.2f} pt (90\\% CI {lo:.2f}--{hi:.2f}); every verdict is for this near-tied regime.}} \\\\",
          "\\midrule", "\\multicolumn{8}{@{}p{\\linewidth}@{}}{" + R6NOTE + "} \\\\",
          "\\bottomrule", "\\end{tabular}", ""]
txt = "\n".join(lines)
# typeset signs as minus signs, not hyphens
import re
txt = re.sub(r"(?<=& )-(?=\d)", "$-$", txt)
open(out, "w").write(txt)
