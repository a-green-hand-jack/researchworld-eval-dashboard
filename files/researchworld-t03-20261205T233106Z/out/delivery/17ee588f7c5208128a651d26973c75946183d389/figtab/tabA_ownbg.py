"""Table A: protocol R split into sampler error and background draw (appendix).

Usage: python3 tabA_ownbg.py RESULTS_DIR OUTPUT.tex
Input (experiment-repo `results/`): ownbg_summary.csv, rows at the library-default budget of protocol R (the largest m of
each cell). Entry = adequate fraction of the R runs and the verdict letter (S: CI lower bound >= .90; U: upper bound < .50;
D: CI inside (.50, .90); B: otherwise), scored against the exact attribution of each run's own K = 100 background ("own":
sampler error only) and against phi*_R of the K_ref = 1000 reference ("ref": sampler, background draw and reference error).
Last column: mean relative L2 between the two targets (the size of the background-draw shift). German MLP was not run.
Writes the tabular only.
"""
import os, sys
import pandas as pd
import style

res, out = sys.argv[1], sys.argv[2]
d = pd.read_csv(os.path.join(res, "ownbg_summary.csv"))
d = d[d.m == d.groupby(["dataset", "model", "explainer"]).m.transform("max")]
L = {"sufficient": "S", "depends": "D", "unreliable": "U", "borderline": "B"}
EXS = [e for e in ("shap_default", "shap_l1off") if e in set(d.explainer)]
f2 = lambda x: (f"{x:.2f}"[1:] if f"{x:.2f}".startswith("0.") else f"{x:.2f}")
cells = sorted({(r.dataset, r.model) for r in d.itertuples()},
               key=lambda k: (list(style.LEVEL_LABEL).index(k[0]), list(style.MODEL_LABEL).index(k[1])))
lines = [r"{\setlength{\tabcolsep}{3.5pt}\begin{tabular}{@{}ll cc cc c@{}}", r"\toprule",
         " & & " + " & ".join(r"\multicolumn{2}{c}{\texttt{%s}}" % e.replace("_", r"\_") for e in EXS) + r" & \\",
         r"\cmidrule(lr){3-4} \cmidrule(lr){5-6}",
         r"Data & Model & own & ref & own & ref & shift \\", r"\midrule"]
prev = None
for ds, md in cells:
    if prev is not None and ds != prev:
        lines.append(r"\addlinespace")
    row = [style.SHORT_LABEL[ds] if ds != prev else "", style.MODEL_LABEL[md]]
    prev = ds
    for ex in EXS:
        q = d[(d.dataset == ds) & (d.model == md) & (d.explainer == ex)]
        row += [f"{f2(q[f'frac_adequate_{k}'].iloc[0])} {L.get(q[f'verdict_{k}'].iloc[0], '')}" for k in ("own", "ref")]
    q = d[(d.dataset == ds) & (d.model == md)]
    row.append(f"{q.mean_relL2_own_vs_ref.mean():.2f}")
    lines.append(" & ".join(row) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}}"]
open(out, "w").write("\n".join(lines) + "\n")
