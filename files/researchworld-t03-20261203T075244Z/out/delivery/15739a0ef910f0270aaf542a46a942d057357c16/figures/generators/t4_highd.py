"""T4: high dimension (Arrhythmia, d=279, XGBoost): fraction of instance x seed units passing both criteria, the rank
criterion alone and the magnitude criterion alone, per estimator and nominal budget, with 95% cluster-bootstrap CI.
Reads results/cells_arrhythmia.csv. `evals` = mean coalitions actually evaluated (permutation and MC stop at whole
antithetic pairs/sweeps). Usage: python t4_highd.py RESULTS_DIR OUTFILE"""
import sys
import pandas as pd

res, out = sys.argv[1], sys.argv[2]
df = pd.read_csv(f"{res}/cells_arrhythmia.csv")
df = df[df.model == "xgb"]
EXP = [("kernel", "KernelSHAP"), ("leverage", "Leverage SHAP"), ("permutation", "PermutationSHAP"), ("mc", "MC-Shapley"),
       ("kernel_unbiased", "Unbiased KernelSHAP")]


def cell(r, k):
    z = lambda v: f"{v:.2f}".lstrip("0") if v < 1 else "1.00"  # CI ends without leading zero, to fit the text width
    return f"{r[k]:.2f} ({z(r[k + '_lo'])}--{z(r[k + '_hi'])})"


rows = []
for i, (e, name) in enumerate(EXP):
    g = df[df.explainer == e].sort_values("budget")
    for j, (_, r) in enumerate(g.iterrows()):
        rows.append(f"{name if j == 0 else ''} & {int(r.budget):,} & {int(round(r.mean_evals)):,} & "
                    f"{cell(r, 'frac_pass')} & {cell(r, 'frac_rank')} & {cell(r, 'frac_mag')} \\\\")
    if i < len(EXP) - 1:
        rows.append(r"\addlinespace")
head = [r"\begin{tabular}{lrrccc}", r"\toprule",
        r"Estimator & $m$ & evals & both & rank only & magnitude only \\", r"\midrule"]
open(out, "w").write("\n".join(head + rows + [r"\bottomrule", r"\end{tabular}"]) + "\n")
