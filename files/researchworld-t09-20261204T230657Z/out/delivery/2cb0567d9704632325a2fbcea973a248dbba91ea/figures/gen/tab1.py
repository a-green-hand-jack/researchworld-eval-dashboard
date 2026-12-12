"""Table 1 (C0): positive control. Bias and RMSE with Monte-Carlo SE where the working model is right
(linear-in-fraction with the fraction feature; linear-in-count with the count feature) vs wrong feature vs DM."""
import os, sys
import numpy as np
import style, data

df = data.core()
GRAPH = os.environ.get("TAB1_GRAPH", "er")
t = df[(df.block == "main") & (df.graph == GRAPH) & (df.p == 0.5) & (df.beta_deg == 0) & (df.sigma > 0) & df.mech.isin(["linear", "count"])]
degs = sorted(t.dbar.round(0).unique())
degs = [d for d in degs if d in (10.0, 40.0, 160.0)]
ESTS = [("dm", "DM"), ("frac", "fraction OLS"), ("count", "count OLS")]
right = {"linear": "frac", "count": "count"}
mechname = {"linear": "linear in fraction", "count": "linear in count"}
def cell(r):
    return f"{r.bias:+.3f}\\,({r.se_bias:.3f}) & {r.rmse:.3f}"
lines = []
lines.append("\\begin{tabular}{@{}llrrrrrr@{}}\\toprule")
lines.append(" & & \\multicolumn{2}{c}{difference in means} & \\multicolumn{2}{c}{fraction OLS} & \\multicolumn{2}{c}{count OLS} \\\\")
lines.append("\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\\cmidrule(l){7-8}")
lines.append("true mechanism & $\\bar d$ & bias (SE) & RMSE & bias (SE) & RMSE & bias (SE) & RMSE \\\\ \\midrule")
for mi, mech in enumerate(["linear", "count"]):
    for di, d in enumerate(degs):
        row = []
        for e, _ in ESTS:
            r = t[(t.mech == mech) & (t.est == e) & (t.dbar.round(0) == d)].iloc[0]
            c = cell(r)
            if e == right[mech]:
                c = f"\\textbf{{{r.bias:+.3f}\\,({r.se_bias:.3f})}} & \\textbf{{{r.rmse:.3f}}}"
            row.append(c)
        lines.append((mechname[mech] if di == 0 else "") + f" & {int(d)} & " + " & ".join(row) + " \\\\")
    if mi == 0: lines.append("\\addlinespace")
lines.append("\\bottomrule\\end{tabular}")
out = sys.argv[1] if len(sys.argv) > 1 else "out/tab1_sanity.tex"
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
R = sorted(t.R.unique())
print("tab1:", data.provenance(), "| graph", GRAPH, "| degrees", degs, "| replications", R, "| gate", sorted(t.gate.unique()))
