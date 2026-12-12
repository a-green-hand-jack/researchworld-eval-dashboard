"""Table main (claim C1): held-out error at k = 1, 3, 5, 10 for the main selection x predictor combinations, per data set.

usage: python tab_main.py EXPERIMENT_REPO OUT_TEX [--experiment random+tgt0.3] [--metric rmse_std] [--ks 1,3,5,10] [--datasets ...]
Reads results/curves_<dataset>.csv. Cells: value (95% bootstrap CI over held-out models); the lowest value (highest for
Spearman metrics) of each data set and k is bold. Rows are (selection, predictor) combinations; rows k = 0 (column mean)
and the leave-one-benchmark-out reference of FA ("all others run") are the anchors. Output is a booktabs tabular body for \\input (no float, no caption).
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--experiment", default="random+tgt0.3"); ap.add_argument("--metric", default="rmse_std")
ap.add_argument("--ks", default="1,3,5,10"); ap.add_argument("--datasets", default=",".join(style.DATA_ORDER))
ap.add_argument("--combos", default="random:ridge,random:knn,random:fa,maxvar:fa,medoids:fa,greedyA_fa:fa")
a = ap.parse_args()
res = os.path.join(a.repo, "results")
ks = [int(x) for x in a.ks.split(",")]; combos = [c.split(":") for c in a.combos.split(",")]
hi_better = a.metric.startswith("spearman")
parts, files, notes = style.load_curves(res, a.experiment, a.metric, a.datasets.split(","))
ncols = len(ks)
L = [r"\begin{tabular}{@{}l" + "r" * ncols + r"@{}}", r"\toprule",
     "Selection + predictor & " + " & ".join(f"$k={k}$" for k in ks) + r" \\"]
for d, t in parts:
    L.append(r"\midrule")
    L.append(rf"\multicolumn{{{ncols + 1}}}{{@{{}}l}}{{\emph{{{style.DATA_NAME[d]}}} ($N={int(pd.read_csv(os.path.join(res, 'datasets.csv')).set_index('dataset').loc[d, 'n_benchmarks'])}$ benchmarks, {int(t.n_heldout_models.max())} held-out models)}} \\")
    cells = {}
    for s, p in combos:
        for k in ks:
            r = t[(t.selector == s) & (t.predictor == p) & (t.k == k)]
            cells[(s, p, k)] = None if r.empty else r.iloc[0]
    best = {k: (max if hi_better else min)([c.value for (s, p, kk), c in cells.items() if kk == k and c is not None], default=None) for k in ks}
    m = t[(t.selector == "none") & (t.k == 0)]
    for s, p in combos:
        row = [f"{style.SEL_NAME[s]} + {style.PRED_NAME[p]}"]
        for k in ks:
            c = cells[(s, p, k)]
            if c is None:
                row.append("--"); continue
            txt = f"{c.value:.2f}" + (f" ({c.ci_lo:.2f}--{c.ci_hi:.2f})")
            row.append(rf"\textbf{{{txt}}}" if np.isclose(c.value, best[k]) else txt)
        L.append(" & ".join(row) + r" \\")
    anchors = []
    if len(m):
        anchors.append(("none run (column mean)", m.iloc[0]))
    fl = t[(t.selector == "LOBO") & (t.predictor == "fa")]
    if len(fl):
        anchors.append(("all others run (ref.)", fl.iloc[0]))
    for name, c in anchors:
        L.append(rf"\emph{{{name}}} & \multicolumn{{{ncols}}}{{c}}{{{c.value:.2f} ({c.ci_lo:.2f}--{c.ci_hi:.2f})}} \\")
L += [r"\bottomrule", r"\end{tabular}"]
open(a.out, "w").write("\n".join(L) + "\n")
style.provenance(a.repo, a.out, files + ["datasets.csv"], f"experiment={a.experiment}, metric={a.metric}, k={ks}; " + "; ".join(notes))
