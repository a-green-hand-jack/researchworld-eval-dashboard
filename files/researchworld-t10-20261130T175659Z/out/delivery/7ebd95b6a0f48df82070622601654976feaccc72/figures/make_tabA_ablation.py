"""Appendix Table 3: the E6 ablation ladder. For each rung, the paired width ratio to PPI++ (ppipp) as min--max over the cells where the rung's
own coverage interval contains 0.95 (only those widths are ranked), with the number of those cells where the verdict is 'narrower'
(paired-ratio CI below 1 - 2%); the in-sample rungs are shown by their minimum coverage instead (they under-cover, their width is not a result).
finite_pop_demo cells are excluded. From ablation.csv. Writes tabA_ablation.tex (a tabular only).
Usage: python3 make_tabA_ablation.py [results_dir] [out.tex]"""
import os, sys
import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
rd = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tabA_ablation.tex")
d = pd.read_csv(os.path.join(rd, "ablation.csv"))
d = d[~d.fp_demo.astype(bool)]

REAL = ["gene_expression", "census_income", "forest", "galaxies"]
G = [("(a) real $f$", lambda x: x.scenario.isin(REAL) & (x.info_set == "f")),
     ("(b) non-mono.", lambda x: x.scenario == "ushape_cont_s0.3_a1"),
     ("(c) monotone", lambda x: x.scenario.isin(["linear_bin", "sigmoid_bin_s1", "step_bin_s0.5"])),
     ("(d) $f{+}X$", lambda x: (x.scenario == "census_income") & (x.info_set == "f+X"))]
XF = [("oracle $\\lambda^\\ast$", "ppipp_oracle"), ("lin-xf", "linear_xfit"), ("iso-xf", "isotonic_xfit"), ("bin-xf", "binned_xfit"),
      ("spl-xf", "spline_xfit"), ("gbm-xf", "gbm_f_xfit"), ("auto-xf", "auto_xfit"), ("gbm$FX$-xf", "gbm_fx_xfit")]
INS = [("lin-in", "linear_insample"), ("iso-in", "isotonic_insample"), ("spl-in", "spline_insample"), ("bin-in", "binned_insample"), ("gbm$FX$-in", "gbm_fx_insample")]
f2 = lambda x: f"{x:.2f}"
def rng(x):
    lo, hi = f2(x.min()), f2(x.max())
    return lo if lo == hi else f"{lo}--{hi}"
f3 = lambda x: f"{x:.3f}".lstrip("0")

L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}l" + "rr@{\\hspace{12pt}}" * (len(G) - 1) + "rr" + r"@{}}", r"\toprule"]
ncell = []
for _, sel in G:
    s = d[sel(d) & (d.method == "ppipp")]
    ncell.append(len(s))
L.append("Rung & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{g} \,[{m}]}}" for (g, _), m in zip(G, ncell)) + r" \\")
L.append("".join(rf"\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}" for i in range(len(G))))
L.append(r"Cross-fitted rungs & " + " & ".join(["ratio & narr."] * len(G)) + r" \\")
L.append(r"\midrule")
for nm, m in XF:
    row = [nm]
    for _, sel in G:
        s = d[sel(d) & (d.method == m)]
        if not len(s):
            row += ["--", "--"]; continue
        cov = s[s.cov_ok.astype(bool)]
        row += [rng(cov.width_ratio_vs_ppipp) if len(cov) else "--",
                f"{(cov.verdict == 'narrower').sum()}/{len(cov)}"]
    L.append(" & ".join(row) + r" \\")
L.append(r"\midrule")
L.append(r"In-sample rungs & " + " & ".join(["min cov. & under"] * len(G)) + r" \\")
L.append(r"\midrule")
for nm, m in INS:
    row = [nm]
    for _, sel in G:
        s = d[sel(d) & (d.method == m)]
        if not len(s):
            row += ["--", "--"]; continue
        row += [f3(s.coverage.min()), f"{s.under_covers.astype(bool).sum()}/{len(s)}"]
    L.append(" & ".join(row) + r" \\")
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
print("wrote", out, "cells", ncell, "draws", sorted(d.n_draws.unique()))
