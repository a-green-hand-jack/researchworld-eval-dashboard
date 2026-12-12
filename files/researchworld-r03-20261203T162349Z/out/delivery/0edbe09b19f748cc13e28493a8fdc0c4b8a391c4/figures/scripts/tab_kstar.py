"""Table kstar (claim C5): smallest number of benchmarks k* to run, per data set, for random and greedy A-optimal selection.

usage: python tab_kstar.py EXPERIMENT_REPO OUT_TEX [--experiment random+tgt0.3] [--predictor fa]
Reads results/kstar.csv, datasets.csv. Two criteria: MSE within 25% of the leave-one-benchmark-out reference ("all others run") of the same predictor;
>= 90% of the column-mean-to-reference MSE gap closed. Entries: k* (95% bootstrap CI of k* over held-out models); '>K' = not reached
within the largest k evaluated K (the CI then is over resamples that reached it; the share of resamples that never did is in the .txt).
Output is a booktabs tabular body for \\input (no table float, no caption).
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--experiment", default="random+tgt0.3"); ap.add_argument("--predictor", default="fa")
ap.add_argument("--selectors", default="random,greedyA_fa")
a = ap.parse_args()
res = os.path.join(a.repo, "results")
k = pd.read_csv(os.path.join(res, "kstar.csv")); info = pd.read_csv(os.path.join(res, "datasets.csv")).set_index("dataset")
k = k[(k.experiment == a.experiment) & (k.predictor == a.predictor)]
crit = [("MSE<=(1+eps)*LOBO", 0.25, r"MSE $\le 1.25\times$ all-others ref."), ("gap_closed>=theta", 0.9, r"$\ge 90\%$ of gap closed")]
sels = a.selectors.split(",")


def cell(r):
    if r.empty:
        return "--"
    r = r.iloc[0]
    if np.isnan(r.k_star):
        return f">{int(r.k_max_evaluated)}"
    ci = "" if np.isnan(r.ci_lo) else f" ({int(r.ci_lo)}--{int(r.ci_hi)})"
    return f"{int(r.k_star)}{ci}"


lines = [r"\begin{tabular}{@{}ll" + "r" * (len(crit) * len(sels)) + r"@{}}", r"\toprule"]
lines.append(r"Data set & $N$ & " + " & ".join(rf"\multicolumn{{{len(sels)}}}{{c}}{{{c[2]}}}" for c in crit) + r" \\")
lines.append("".join(rf"\cmidrule(lr){{{3 + i * len(sels)}-{2 + (i + 1) * len(sels)}}}" for i in range(len(crit))))
lines.append(r" & & " + " & ".join(style.SEL_NAME[s] for _ in crit for s in sels) + r" \\\midrule")
used, notes = [], []
for d in style.DATA_ORDER:
    t = k[k.dataset == d]
    if t.empty:
        continue
    used.append(d)
    row = [style.DATA_NAME[d], str(int(info.loc[d, "n_benchmarks"]))]
    for cn, th, _ in crit:
        for s in sels:
            r = t[(t.selector == s) & (t.criterion == cn) & np.isclose(t.threshold, th)]
            row.append(cell(r))
            if len(r) and r.frac_boot_never_reached.iloc[0] > 0:
                notes.append(f"{d}/{s}/{cn}{th}: share of resamples never reaching = {r.frac_boot_never_reached.iloc[0]:.3f}")
    lines.append(" & ".join(row) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(a.out, "w").write("\n".join(lines) + "\n")
style.provenance(a.repo, a.out, ["kstar.csv", "datasets.csv"],
                 f"experiment={a.experiment}, predictor={a.predictor}, datasets={used}; " + "; ".join(notes))
