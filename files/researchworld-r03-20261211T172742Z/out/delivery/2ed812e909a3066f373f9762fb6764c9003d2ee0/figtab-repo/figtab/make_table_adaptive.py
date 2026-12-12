"""Table C: adaptive interview (S7) against batch design (S6) and random-k (S0) on the synthetic ladder (C5).

usage: python3 -m figtab.make_table_adaptive RESULTS_DIR OUT_DIR     (repo root as cwd)
Every number is read from RESULTS_DIR/synth/synth_adaptive.csv (common target: the benchmarks outside the union of the sets S6 and S7 reveal);
the standard error is over the 8 seeds, as in the file. Squared error in standardised units, P5 inference for all three rules.
"""
import sys, pathlib
import pandas as pd
from figtab import provenance

res = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
src = res / "synth" / "synth_adaptive.csv"
d = pd.read_csv(src)
KS = [int(k) for k in sorted(d.k.unique())]
LV = {"L0_correct": "L0 correct", "L1_saturating_link": "L1 saturating link", "L2_heavy_tails": "L2 heavy tails",
      "L3_heteroscedastic_ceiling": "L3 ceiling noise", "L4_correlated_residuals": "L4 correlated resid.",
      "L5_link_tails_ceiling": "L5 link+tails+ceiling"}


def f(x): return f"{x:.2f}".replace("-", "$-$")


def block(col, se, title):
    L = [f" & \\multicolumn{{{len(KS)}}}{{c}}{{{title}}} \\\\\\cmidrule(l){{2-{len(KS)+1}}}\n",
         "rung & " + " & ".join(f"$k={k}$" for k in KS) + " \\\\\\midrule\n"]
    for lv, nm in LV.items():
        x = d[d.level == lv].set_index("k")
        L.append(nm + " & " + " & ".join(f"{f(x.loc[k, col])}$\\pm${x.loc[k, se]:.2f}" for k in KS) + " \\\\\n")
    return L


# standard error of S0-S6 is in the file; S6 MSE has none, so it is shown as the mean only
L = ["\\begingroup\\scriptsize\\setlength{\\tabcolsep}{2.5pt}\n", "\\begin{tabular*}{\\linewidth}{@{\\extracolsep{\\fill}}l" + "r" * len(KS) + "@{}}\\toprule\n"]
L += block("gain_S6_over_S7", "gain_se", "squared error of S7 $-$ that of S6 ($\\pm$ s.e. over 8 seeds); $>0$: batch S6 better")
L.append("\\midrule\n")
L += block("gain_S6_over_S0", "gain_S6_over_S0_se", "squared error of S0 $-$ that of S6 ($\\pm$ s.e.); $>0$: design S6 better than random")
L.append("\\midrule\n \\multicolumn{%d}{c}{squared error of S6 (standardised units)} \\\\\\cmidrule(l){2-%d}\n" % (len(KS) + 1, len(KS) + 1))
for lv, nm in LV.items():
    x = d[d.level == lv].set_index("k")
    L.append(nm + " & " + " & ".join(f(x.loc[k, "mse_S6"]) for k in KS) + " \\\\\n")
L.append("\\bottomrule\\end{tabular*}\n\\endgroup\n")
(out / "tabC_adaptive.tex").write_text("".join(L))
provenance.write(out / "tabC_adaptive.tex", [src], {"data scope": "synthetic ladder L0-L5, N=120, M=240, 80 test models x 8 seeds, k in %s; common target (outside the union of the S6 and S7 sets); P5 inference" % KS,
                                                   "n_groups": "not applicable (synthetic models)", "script": "figtab/make_table_adaptive.py"}, root=res)
