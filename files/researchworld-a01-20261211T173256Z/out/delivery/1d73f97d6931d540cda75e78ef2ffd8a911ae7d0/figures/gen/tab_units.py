"""Table 4 (test R5): do the rule orderings depend on the unit of the boost budget?  Median minimal budget B* to reach first place, in points, in
sigma (per-task standard error of the score) and as a fraction of headroom, with the rank of the rule (1 = cheapest) in parentheses, for HELM and OLLB-37;
the Kendall tau between the orderings is in tab_verdicts.  Input: analysis/units_bstar.csv. Usage: tab_units.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
from data import *
from style import rl
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
u = rd(res, os.path.join("analysis", "units_bstar.csv"))
BOARDS = [("helm", "HELM"), ("olb_fine", "OLLB-37")]; UNITS = [("points", "points", "%.1f"), ("sigma", r"$\sigma$", "%.2f"), ("headroom", "headroom", "%.2f")]
RULES_ = ["mean", "median", "plurality", "borda", "copeland", "min"]
L = [r"\begin{tabular}{@{}l" + "r" * 6 + "@{}}", r"\toprule", " & " + " & ".join(r"\multicolumn{3}{c}{%s}" % n for _, n in BOARDS) + r" \\",
     r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}", "rule & " + " & ".join(n for _ in BOARDS for _, n, _ in UNITS) + r" \\", r"\midrule"]
tab = {}
for b, _ in BOARDS:
    for un, _, _ in UNITS:
        d = u[(u.board == b) & (u.unit == un)].set_index("rule").bstar_median; tab[(b, un)] = (d, d.rank(method="min").astype(int))
for r in RULES_:
    cells = []
    for b, _ in BOARDS:
        for un, _, f in UNITS:
            d, rk = tab[(b, un)]; cells.append(f % d[r] + f" ({rk[r]})" if r in d.index else "--")
    L.append(f"{rl(r)} & " + " & ".join(cells) + r" \\")
L += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_units.tex"), "w").write("\n".join(L) + "\n")
json.dump({"n_per_cell": u.groupby(["board", "unit"]).n.agg(["min", "max"]).reset_index().to_dict("records"), **provenance(res)}, open(os.path.join(out, "tab_units.json"), "w"), indent=1)
