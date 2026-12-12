"""T1: condition table (error and k*(0.1) by split condition, per source).
Run: python3 tab1_conditions.py <results_dir> <outdir>
Reads conditions.csv (rows with optimistic_reference == False: same-predictor full-information
reference). Writes <outdir>/T1_conditions.tex, a booktabs tabular fragment.
E = mean std. RMSE (fixed targets, factor predictor); numbers in brackets are 95 % CIs
(organisation bootstrap); k* is a grid value, interval from resampled test organisations.
"""
import sys
import pandas as pd
import common

resdir, outdir = sys.argv[1], sys.argv[2]
con, p1 = common.load(resdir, "conditions.csv")
con = con[~con.optimistic_reference.astype(bool)]
if "source" not in con:
    con = con.rename(columns={"data": "source"})
NAME = {"iid": r"i.i.d.\ (optimistic)", "lofo": "org.-held-out",
        "temporal_q0.4": "later 40 \\%", "temporal_q0.6": "later 60 \\%",
        "temporal_q0.8": "later 80 \\%", "topq": "top 20 \\% models"}
ORDER = list(NAME)
f = lambda x: f"{x:.2f}"
ci = lambda e, lo, hi: f"{f(e)} [{f(lo)}, {f(hi)}]"
lines = [r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
         r"condition & $n$ test & rand.\ 16 & greedy 4 & greedy 16 & all $C$ & $k^*(0.1)$ \\",
         r"\midrule"]
srcs = [s for s in ("ollb1", "mteb") if s in set(con.source)]
for n, src in enumerate(srcs):
    d = con[con.source == src].set_index("cond")
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}, $|C|\approx{d.absC.mean():.0f}$}} \\")
    for c in ORDER:
        if c not in d.index: continue
        r = d.loc[c]
        lines.append(" & ".join([NAME[c], f"{int(r.n_test)}",
                                 f(r.random_k16_E), f(r.greedyA_k4_E), f(r.greedyA_k16_E), f(r.full_E),
                                 f"{int(r.kstar_0_1)} [{int(r.kstar_lo)}, {int(r.kstar_hi)}]"]) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{outdir}/T1_conditions.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(outdir, "T1_conditions", "tab1_conditions.py", [p1])
