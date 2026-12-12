"""Table of the score matrices: benchmarks N, models M, complete rows (the pool of held-out models), missing share, families.
usage: tab_data.py -> results/tables/data_summary.csv, paper/tables/tab_data.tex"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *
rows = []
for s in SUITES:
    X = pd.read_csv(os.path.join(ROOT, "data", "suites", f"{s}.csv"), index_col=0)
    fam = [family(s, m) for m in X.index]
    cats = pd.read_csv(os.path.join(ROOT, "data", "suites", f"{s}_meta.csv"), index_col=0)["category"]
    rows.append(dict(suite=s, N=X.shape[1], M=X.shape[0], complete=int((~X.isna().any(axis=1)).sum()), missing=float(X.isna().values.mean()),
                     families=len(set(fam)), categories=cats.nunique()))
d = pd.DataFrame(rows); d.to_csv(os.path.join(TAB, "data_summary.csv"), index=False)
L = ["\\begin{tabular}{l r r r r r r}", "\\toprule", "Matrix & $N$ & $M$ & complete rows & missing & families & categories \\\\", "\\midrule"]
for r in rows:
    L.append(f"{LABEL[r['suite']]} & {r['N']} & {r['M']} & {r['complete']} & {100 * r['missing']:.1f}\\% & {r['families']} & {r['categories']} \\\\")
L += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(ROOT, "paper", "tables", "tab_data.tex"), "w").write("\n".join(L) + "\n")
print(d.to_string())
