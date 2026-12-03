"""Compare the tables of a clean reduced-mode run (run_all.sh reduced, no Borda/Copeland) with the delivered full-run tables.
Usage: python analysis/compare_reduced.py REDUCED_ROOT -> results/tables/reduced_vs_full.csv
For each CSV of results/release and results/tables present in both: rows are matched on all non-float columns (plus an occurrence counter);
a reduced row is `equal` if every float column agrees within rtol 1e-6 (atol 1e-9), `differs` otherwise, `absent_in_full` if no row of the full run has the same non-float columns (a row of a statistic that changes with the rule set, or one that is only in the reduced run).
Rows of the full run without a counterpart (the Borda/Copeland rows and what depends on them) are counted as `full_only`."""
import os, sys
import numpy as np, pandas as pd
from common import ROOT

red = sys.argv[1]
out = []
for sub in ["release", "tables"]:
    for f in sorted(os.listdir(f"{ROOT}/results/{sub}")):
        if not f.endswith(".csv"):
            continue
        pr, pf = f"{red}/results/{sub}/{f}", f"{ROOT}/results/{sub}/{f}"
        if not os.path.exists(pr):
            out.append(dict(file=f"{sub}/{f}", status="not produced in reduced mode"))
            continue
        a, b = pd.read_csv(pr), pd.read_csv(pf)
        cols = [c for c in a.columns if c in b.columns]
        fl = [c for c in cols if a[c].dtype.kind == "f" and b[c].dtype.kind == "f"]
        key = [c for c in cols if c not in fl]
        a, b = a[cols].copy(), b[cols].copy()
        a["_k"] = a.groupby(key, dropna=False).cumcount(); b["_k"] = b.groupby(key, dropna=False).cumcount()
        m = a.merge(b, on=key + ["_k"], how="outer", suffixes=("_r", "_f"), indicator=True)
        both = m[m._merge == "both"]
        ok = np.ones(len(both), bool)
        for c in fl:
            x, y = both[c + "_r"].values, both[c + "_f"].values
            ok &= (np.isclose(x, y, rtol=1e-6, atol=1e-9, equal_nan=True))
        out.append(dict(file=f"{sub}/{f}", status="compared", rows_reduced=len(a), rows_full=len(b), equal=int(ok.sum()), differs=int((~ok).sum()),
                        absent_in_full=int((m._merge == "left_only").sum()), full_only=int((m._merge == "right_only").sum())))
o = pd.DataFrame(out)
o.to_csv(f"{ROOT}/results/tables/reduced_vs_full.csv", index=False)
print(o.to_string())
