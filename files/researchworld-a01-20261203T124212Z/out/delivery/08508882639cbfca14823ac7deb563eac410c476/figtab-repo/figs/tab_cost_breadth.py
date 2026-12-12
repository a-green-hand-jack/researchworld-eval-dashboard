"""Table 2: median cost (depth) and minimum breadth k* to be first, per rule and leaderboard, with bootstrap 95% CI of the median.
Usage: python3 tab_cost_breadth.py EXP_DIR OUTDIR [CAP]
Same 30 targets (positions 2..31 of the mean ranking), ceiling CAP (default 100) and bootstrap (2000 resamples, seed 0) as
Figure 2 (breadth CI computed here; cost median and CI read from summary/paired_rules.csv, asserted equal to the median recomputed from main_*.csv).  Writes OUTDIR/tab_cost_breadth.tex (+ .json with the numbers and provenance)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ROWS = ["mean", "zmean", "geo", "min", "median", "borda", "wins", "condorcet"]   # the 8 rules of Table 2 (pooled mean: HELM only, appendix figures)
exp, out = sys.argv[1:3]
cap = sys.argv[3] if len(sys.argv) > 3 else "100"
def f(med, lo, hi, d=0):
    fmt = "%.{0}f [%.{0}f, %.{0}f]".format(d)
    return fmt % (med, lo, hi)
PR = pd.read_csv(res(exp, "summary", "paired_rules.csv"))
PR = PR[(PR.cap.astype(str) == cap) & (PR.cost_model == "linear")]
data, meta = {}, {"cap": cap, "target_set": "positions 2..31 of the mean ranking (30 models)", "cells": {}}
for ds in ["helm", "olb"]:
    cost, br, _ = per_target(exp, ds, cap); data[ds] = (cost, br)
L = [r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{@{}lcccc@{}}", r"\toprule",
     r" & \multicolumn{2}{c}{HELM-MMLU ($m{=}57$)} & \multicolumn{2}{c}{Open LLM Leaderboard ($m{=}6$)} \\",
     r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
     r"Rule & cost (points) & breadth $k^*$ & cost (points) & breadth $k^*$ \\", r"\midrule"]
for r in ROWS:
    cells = []
    for ds in ["helm", "olb"]:
        cost, br = data[ds]
        for tab, d in [(cost, 1), (br, 0)]:
            if r not in tab.columns: cells.append("--"); continue
            x = tab[r].values.astype(float); assert np.isfinite(x).all()
            lo, hi = boot_median_ci(x); med = np.median(x)
            if tab is cost:   # cost cells are experiment-repo's own: median and bootstrap CI from summary/paired_rules.csv
                q = PR[(PR.dataset == ds) & (PR.rule == r)].iloc[0]
                assert abs(q.cost_median - med) < 1e-6 and q.n_targets == len(x)
                med, lo, hi = q.cost_median, q.cost_lo, q.cost_hi
            cells.append(f(med, lo, hi, 0 if tab is br else (0 if ds == "helm" else 1)))
            meta["cells"][f"{ds}/{r}/{'breadth' if tab is br else 'depth'}"] = dict(median=med, ci95=[lo, hi], n_zero=int((x == 0).sum()))
    L.append(NAME[r].replace("%", r"\%") + " & " + " & ".join(cells) + r" \\")
L += [r"\bottomrule", r"\end{tabular}"]
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "tab_cost_breadth.tex"), "w").write("\n".join(L) + "\n")
json.dump({**meta, **provenance(exp, [f"main_{d}_{cap}.csv" for d in ["helm", "olb"]] + ["summary/paired_rules.csv"])}, open(os.path.join(out, "tab_cost_breadth.json"), "w"), indent=1, default=float)
print("\n".join(L))
