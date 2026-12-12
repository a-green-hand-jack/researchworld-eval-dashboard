"""Table A: the explanation-level criterion over the relative-L2 tolerance (appendix).

Usage: python3 tabA_tolerance.py RESULTS_DIR OUTPUT.tex
Input (experiment-repo `results/`): l2_threshold_curve.csv, rows with default_stochastic = 1 and is_default = 1 (the nine
cells where the library default is stochastic, at the library-default budget), protocol F.
Entry = adequate fraction at tolerance 0.10 / 0.20 / 0.30 (relative L2 of a run to phi*, instance adequate if >= 90% of its
20 runs are within it; no sign condition) and the verdict letter (S: CI lower bound >= .90; U: upper bound < .50;
D: CI inside (.50, .90); B: otherwise), for shap_default and shap_l1off. Writes the tabular only.
"""
import os, sys
import pandas as pd
import style

res, out = sys.argv[1], sys.argv[2]
d = pd.read_csv(os.path.join(res, "l2_threshold_curve.csv"))
d = d[(d.default_stochastic == 1) & (d.is_default == 1)]
L = {"sufficient": "S", "depends": "D", "unreliable": "U", "borderline": "B"}
TOLS = sorted(d.tol_rel_l2.unique())
EXS = [e for e in ("shap_default", "shap_l1off") if e in set(d.explainer)]
f2 = lambda x: (f"{x:.2f}"[1:] if f"{x:.2f}".startswith("0.") else f"{x:.2f}")
cells = sorted({(r.dataset, r.model) for r in d.itertuples()},
               key=lambda k: (list(style.LEVEL_LABEL).index(k[0]), list(style.MODEL_LABEL).index(k[1])))
nt = len(TOLS)
lines = [r"{\setlength{\tabcolsep}{3.5pt}\begin{tabular}{@{}ll " + ("c" * nt + " ") * len(EXS) + r"@{}}", r"\toprule",
         " & & " + " & ".join(r"\multicolumn{%d}{c}{\texttt{%s}}" % (nt, e.replace("_", r"\_")) for e in EXS) + r" \\",
         " ".join(r"\cmidrule(lr){%d-%d}" % (3 + i * nt, 2 + (i + 1) * nt) for i in range(len(EXS))),
         "Data & Model & " + " & ".join(f"{t:.2f}" for _ in EXS for t in TOLS) + r" \\", r"\midrule"]
prev = None
for ds, md in cells:
    if prev is not None and ds != prev:
        lines.append(r"\addlinespace")
    row = [style.SHORT_LABEL[ds] if ds != prev else "", style.MODEL_LABEL[md]]
    prev = ds
    for ex in EXS:
        for t in TOLS:
            q = d[(d.dataset == ds) & (d.model == md) & (d.explainer == ex) & (abs(d.tol_rel_l2 - t) < 1e-9)]
            row.append(f"{f2(q.frac_adequate.iloc[0])} {L.get(q.verdict.iloc[0], '')}" if len(q) else "--")
    lines.append(" & ".join(row) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}}"]
open(out, "w").write("\n".join(lines) + "\n")
