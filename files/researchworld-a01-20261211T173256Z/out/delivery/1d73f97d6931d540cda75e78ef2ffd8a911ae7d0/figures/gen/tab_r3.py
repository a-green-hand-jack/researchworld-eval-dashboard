"""Table tab_r3 (claim C6, test R3): what predicts the price within a rule.  Target log(depth/m) at B=100; predictor log gap to the incumbent in the rule's own aggregate.
Columns (all R^2): 'HELM fit' = HELM coefficients applied unchanged (the pre-registered test, threshold 0.90; 95% CI), 'intercept' = only the intercept re-estimated on the
test board, 'gap' = refit on the test board, grouped 5-fold CV by family, gap alone, 'gain' = CV R^2 gain from dispersion + headroom (95% CI).  The mean is exact (R^2 = 1) and omitted.
Source: analysis/e4.csv, rows spec = gap.  Usage: tab_r3.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
from data import *
from style import rl
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
e = rd(res, os.path.join("analysis", "e4.csv")); g = e[e.spec == "gap"].set_index("rule")
RULES_ = ["borda", "median", "min", "copeland", "plurality"]
BOARDS = [("olb6", "OLLB-6", "tab_r3"), ("olb_fine", "OLLB-37", "tab_r3_fine")]   # main table: OLLB-6; the 29-target OLLB-37 board in the appendix table
def n(v):
    s = f"{v:.0f}" if abs(v) >= 10 else f"{v:.2f}"
    if s in ("-0.00", "0.00"): return "0.00"
    return ("$-$" + s[1:]) if s.startswith("-") else s
def cell(x, c, ci=True):
    v = x[c]
    if pd.isna(v): return "--"
    if v < -1000: return "$<-1000$"   # plurality: its gap is a count of task wins that scales with m; the CI of such a value carries no information
    return n(v) + (f" [{n(x[c + '_lo'])}, {n(x[c + '_hi'])}]" if ci else "")
rows = []
for bd, nm, fn in BOARDS:
    L = [r"{\fontsize{8}{9.5}\selectfont\setlength{\tabcolsep}{2.5pt}", r"\begin{tabular}{@{}l l c c l@{}}", r"\toprule", r"rule & HELM fit & intercept & gap & gain \\", r"\midrule"]
    for r in RULES_:
        x = g.loc[r]; k = int(x[f"n_{bd}"])
        if k == 0: continue
        L.append(" & ".join((rl(r), cell(x, f"r2_heldout_{bd}"), n(x[f"r2_shift_{bd}"]), n(x[f"r2_cvgap_{bd}"]), cell(x, f"dcv_{bd}"))) + r" \\")
        rows.append(dict(board=bd, rule=r, n=k, **{c: x[c] for c in g.columns if bd in c}))
    L += [r"\bottomrule", r"\end{tabular}}"]
    open(os.path.join(out, fn + ".tex"), "w").write("\n".join(L) + "\n")
pd.DataFrame(rows).to_csv(os.path.join(out, "tab_r3.csv"), index=False)
json.dump(provenance(res), open(os.path.join(out, "tab_r3.json"), "w"), indent=1)
