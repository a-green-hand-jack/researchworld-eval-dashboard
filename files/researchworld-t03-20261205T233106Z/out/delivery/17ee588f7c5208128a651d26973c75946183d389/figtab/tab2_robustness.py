"""Table 2 (needs graphicx for the rotated headers): do the verdicts survive the other ways of asking? (verdict robustness)

Usage: python3 tab2_robustness.py RESULTS_DIR OUTPUT.tex [common|default]
Input: experiment-repo `results/cell_summary.csv` (protocol F, complete cells): `verdict` and `verdict_<v>` for the variants
cap99 (Cap_3 >= .99), k1, k5, k10 (Cap_k), p50, p99 (instance probability .50 / .99), caponly (no sign condition),
l2 (explanation-level criterion rel-L2 <= .10); `robust` = 1 if main, cap90, cap99, k1, k5, p50, p99 agree.
One row per dataset x model, for each explainer the verdict letters (S sufficient, D depends, U unreliable, B borderline) at one
budget: `common` (m = 128; Arrhythmia m = 256) or `default` (library default; cells that enumerate at the default are left out).
Last column per explainer: * where `robust` = 0 (the main verdict flips under at least one variant). Tabular only.
"""
import os, sys
import numpy as np
import pandas as pd
import style

res, out = sys.argv[1], sys.argv[2]
at = sys.argv[3] if len(sys.argv) > 3 else "common"
L = {"sufficient": "S", "depends": "D", "unreliable": "U", "borderline": "B"}
VARS = [("verdict", "main"), ("verdict_cap99", "$\\mathrm{Cap}_3\\geq.99$"), ("verdict_k1", "$\\mathrm{Cap}_1$"),
        ("verdict_k5", "$\\mathrm{Cap}_5$"), ("verdict_k10", "$\\mathrm{Cap}_{10}$"), ("verdict_p50", "$P\\geq.5$"),
        ("verdict_p99", "$P\\geq.99$"), ("verdict_caponly", "no sign test"), ("verdict_l2", "rel-L2")]
rot = lambda t: r"\rotatebox{90}{" + t + "}"
cs = pd.read_csv(os.path.join(res, "cell_summary.csv"))
cs = cs[(cs.protocol == "F") & (cs.complete == 1)]
cs = cs[cs.is_default == 1] if at == "default" else cs[cs.m == cs.dataset.map(lambda d: 256 if d == "arrhythmia" else 128)]
if at == "default":
    cs = cs[cs.exact_by_construction == 0]
EX = [e for e in style.EXPLAINER_LS if e in set(cs.explainer)]
cells = sorted({(r.dataset, r.model) for r in cs.itertuples()},
               key=lambda k: (list(style.LEVEL_LABEL).index(k[0]), list(style.MODEL_LABEL).index(k[1])))
nv = len(VARS)
head = r"{\setlength{\tabcolsep}{2.5pt}\begin{tabular}{@{}ll" + (" " + "c" * nv + "c") * len(EX) + r"@{}}"
lines = [head, r"\toprule", " & & " + " & ".join(r"\multicolumn{%d}{c}{\texttt{%s}}" % (nv + 1, e.replace("_", r"\_")) for e in EX) + r" \\",
         "".join(r"\cmidrule(lr){%d-%d}" % (3 + i * (nv + 1), 3 + i * (nv + 1) + nv) for i in range(len(EX))),
         "Data & Model" + "".join(" & " + " & ".join(rot(v[1]) for v in VARS) + " & " + rot("flips") for _ in EX) + r" \\", r"\midrule"]
prev = shown = None
for ds, md in cells:
    if prev is not None and ds != prev:
        lines.append(r"\addlinespace")
    prev = ds
    row = [style.SHORT_LABEL[ds] if ds != shown else "", style.MODEL_LABEL[md]]
    shown = ds
    for ex in EX:
        q = cs[(cs.dataset == ds) & (cs.model == md) & (cs.explainer == ex)]
        if q.empty:
            row += ["--"] * (nv + 1)
            continue
        r = q.iloc[0]
        row += [L.get(r[c], "--") if (c in r.index and isinstance(r[c], str)) else "--" for c, _ in VARS]
        row.append("*" if r.get("robust", 1) == 0 else "")
    lines.append(" & ".join(row) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}}"]
open(out, "w").write("\n".join(lines) + "\n")
