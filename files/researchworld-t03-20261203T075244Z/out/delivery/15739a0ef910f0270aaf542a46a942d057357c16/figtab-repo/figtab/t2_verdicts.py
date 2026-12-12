"""T2: smallest budget m whose cell verdict is "sufficient" (frac_pass >= 0.95), per dataset x estimator x model.

Reads results/cells_<dataset>.csv. ">M" = not reached up to the largest budget M run for that dataset.
"--" = model not run on that dataset; italic: Arrhythmia LR (additive in the explained output, exact to ~1e-8).
Usage: python t2_verdicts.py RESULTS_DIR OUTFILE
"""
import sys, glob
import pandas as pd

res, outfile = sys.argv[1], sys.argv[2]
import style as S
cells = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(f"{res}/cells_*.csv"))])
NAMES = {"pima": "Pima", "acs_income": "ACS-Income", "acs_employment": "ACS-Employment", "german": "German", "arrhythmia": "Arrhythmia"}
EXP = [("kernel", "KernelSHAP"), ("permutation", "PermutationSHAP"), ("leverage", "Leverage SHAP"), ("mc", "MC-Shapley"),
       ("kernel_unbiased", "Unbiased KernelSHAP")]
MODELS = [("lr", "LR"), ("rf", "RF"), ("xgb", "XGB"), ("mlp", "MLP")]
dss = sorted(cells.dataset.unique(), key=lambda d: cells[cells.dataset == d].d.iloc[0])
L = [r"\begin{tabular}{llrrrr}", r"\toprule", "Dataset & Estimator & " + " & ".join(m for _, m in MODELS) + r" \\", r"\midrule"]
for i, d in enumerate(dss):
    dc = cells[cells.dataset == d]
    mx = int(dc.budget.max())
    for j, (e, el) in enumerate(EXP):
        row = []
        for m, _ in MODELS:
            allq = dc[(dc.explainer == e) & (dc.model == m)]
            q = allq[allq.verdict == "sufficient"]
            v = "--" if allq.empty else f"{int(q.budget.min()):,}" if len(q) else f"$>${mx:,}"
            row.append(f"\\textit{{{v}}}" if d == "arrhythmia" and m == "lr" else v)  # LR is additive at d=279: a limiting case
        lab = f"{NAMES[d]} ($d$={int(dc.d.iloc[0])})" if j == 0 else ""
        L.append(f"{lab} & {el} & " + " & ".join(row) + r" \\")
    if i < len(dss) - 1:
        L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}"]
open(outfile, "w").write("\n".join(L) + "\n")
