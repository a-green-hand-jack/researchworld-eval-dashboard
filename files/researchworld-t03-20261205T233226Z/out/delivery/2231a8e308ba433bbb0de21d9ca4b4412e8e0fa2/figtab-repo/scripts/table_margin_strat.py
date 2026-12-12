"""Appendix A6: margin-stratified instances against the population instances.

results/operating_points_tidy.csv, estimator `kernel_paired` (KS), tau = --tau, estimand vs_reference. Per cell and claim two operating points
(smallest grid budget with >= 90% of the instances at per-instance reliability >= tau): in the 100 population instances (random test rows) and in the
100 margin-stratified instances (25 in each quartile of |p - 0.5| of the test pool; `instance_set` margin_strat; a stratified sample, not a population).
Cell text "population / stratified"; `<=` = grid floor of the dataset, `n.r.` not reached. Last rows: the number of cells (of those where both are reached)
in which the stratified operating point is larger, equal, smaller.
usage: table_margin_strat.py RESULTS_DIR OUT.tex [--tau 0.9]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--tau", type=float, default=0.9); a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
CL = ["top1", "topk3", "rbo", "rank3exact", "sign", "rel_l2_le_0.10"]
SHORT = {"top1": "top-1", "topk3": "top-3 set", "rbo": "RBO", "rank3exact": "top-3 exact", "sign": "sign", "rel_l2_le_0.10": "rel.\\ $L_2$"}
o = pd.read_csv(f("operating_points_tidy.csv"))
o = o[(o.estimator == "kernel_paired") & (o.estimand == "vs_reference") & (o.tau == a.tau)]
s = pd.read_csv(f("setting_level.csv"))
floor = s[(s.estimator == "kernel_paired")].groupby("dataset").budget.min()

def one(d, m, c, iset):
    x = o[(o.instance_set == iset) & (o.dataset == d) & (o.model == m) & (o.claim == c)]
    assert len(x) == 1, (d, m, c, iset)
    return x.op_ii_budget.iloc[0]

def txt(b, d):
    if np.isnan(b): return "n.r."
    return (r"$\leq$" if b <= floor[d] else "") + f"{int(b)}"

rows, cmp_ = [], {c: [0, 0, 0] for c in CL}
for d in fs.DATASETS:
    for m in fs.MODELS:
        r = [f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}"]
        for c in CL:
            p, q = one(d, m, c, "population"), one(d, m, c, "margin_strat")
            r.append(f"{txt(p, d)} / {txt(q, d)}")
            if not (np.isnan(p) or np.isnan(q)): cmp_[c][0 if q > p else 1 if q == p else 2] += 1
        rows.append(r)
rows.append(None)
for k, lab in enumerate(["cells: stratified larger", "cells: equal", "cells: stratified smaller"]):
    rows.append([lab] + [str(cmp_[c][k]) for c in CL])
open(a.out, "w").write(tex.tabular([""] + [SHORT[c] for c in CL], rows, "l" + "r" * len(CL), colsep=3, size=r"\footnotesize"))
manifest.record(a.out, "scripts/table_margin_strat.py", [f("operating_points_tidy.csv"), f("setting_level.csv")])
print("wrote", a.out)
