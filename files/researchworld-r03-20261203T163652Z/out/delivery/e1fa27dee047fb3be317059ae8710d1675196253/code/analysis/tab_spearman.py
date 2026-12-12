"""Rank agreement: Spearman correlation, across held-out models, between predicted and observed score of a target benchmark, averaged over the
target benchmarks, folds and random draws (fixed-target protocol, seed 0). Descriptive (no interval): one value per suite, selector, predictor, k.
usage: tab_spearman.py -> results/tables/spearman.csv, paper/tables/tab_spearman.tex"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
PT = os.path.join(ROOT, "paper", "tables")
rows = []
for s in SUITES:
    f = os.path.join(RAW, f"{s}__family__ft30_rank.csv")
    if not os.path.exists(f): continue
    d = pd.read_csv(f)
    g = d[d.k.isin([3, 5]) & d.selector.isin(["random", "medoid", "emp", "none"])].groupby(["selector", "predictor", "k"]).spearman.mean().reset_index()
    g["suite"] = s; rows.append(g)
df = pd.concat(rows); df.to_csv(os.path.join(TAB, "spearman.csv"), index=False)
lines = ["\\begin{tabular}{l rrr rrr}", "\\toprule", " & \\multicolumn{3}{c}{$k=3$} & \\multicolumn{3}{c}{$k=5$} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}", "Suite & rand. & k-med. & emp. & rand. & k-med. & emp. \\\\", "\\midrule"]
for s in SUITES:
    x = df[df.suite == s]
    if x.empty: continue
    cells = []
    for kk in (3, 5):
        for sel in ("random", "medoid", "emp"):
            y = x[(x.predictor == "fa") & (x.selector == sel) & (x.k == kk)]
            cells.append(f"{y.spearman.iloc[0]:.2f}" if len(y) else "--")
    lines.append(f"{LABEL[s]} & " + " & ".join(cells) + " \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(PT, "tab_spearman.tex"), "w").write("\n".join(lines) + "\n")
print(df.pivot_table(index=["suite"], columns=["predictor", "selector", "k"], values="spearman").round(2).to_string())
