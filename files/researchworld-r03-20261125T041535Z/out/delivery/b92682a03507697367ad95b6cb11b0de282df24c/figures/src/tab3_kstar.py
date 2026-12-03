"""T3: k* by selector, for the factor predictor, two references, delta in {0.05, 0.1, 0.25}, per source.
Run: python3 tab3_kstar.py <results_dir> <outdir>
Reads kstar.csv (main run, cond == lofo, predictor == factor). reference `same` = all of C with the same predictor;
`best` = best of six predictors with all of C (target-informed, optimistic_reference == True).
Cell: k* [lo, hi] (grid values; lo, hi = 2.5/97.5 percentiles over organisation-bootstrap resamples that reach the
reference). `n.r.` = no grid k reaches the reference at the point estimate; $^\\ddagger$ = at least 5 % of the resamples
do not reach it (the interval is conditional on reaching it). k* equal to |C| is printed `$|C|$`.
Selectors present in kstar.csv only (wrapper, stratified and max-variance have no k* rows).
Writes <outdir>/T3_kstar.tex.
"""
import sys
import pandas as pd
import common

R, out = sys.argv[1], sys.argv[2]
ks, p1 = common.load(R, "kstar.csv"); ks = common.norm_source(ks)
ks = ks[(ks.cond == "lofo") & (ks.predictor == "factor")]
SEL = [("random", "random"), ("qr", "pivoted QR"), ("greedyMI", "greedy log-det"), ("greedyA", "greedy A-optimal")]
assert set(ks.selector) <= {s for s, _ in SEL}, set(ks.selector)
DELTAS = (0.05, 0.1, 0.25)

def kv(v, absC):
    return r"$|C|$" if v >= absC - 0.5 else f"{int(round(v))}"

def cell(r):
    if not bool(r.reached_at_point):
        return "n.r."
    s = f"{kv(r.kstar, r.absC)} [{kv(r.lo, r.absC)}, {kv(r.hi, r.absC)}]"
    return s + (r"$^\ddagger$" if r.not_reached_share >= 0.05 else "")

lines = [r"\begingroup\scriptsize\setlength{\tabcolsep}{3.5pt}",
         r"\begin{tabular}{@{}lcccccc@{}}", r"\toprule",
         r"& \multicolumn{3}{c}{reference: all $C$, same predictor} & \multicolumn{3}{c}{reference: all $C$, best predictor} \\",
         r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
         r"selector & $\delta{=}0.05$ & $\delta{=}0.1$ & $\delta{=}0.25$ & $\delta{=}0.05$ & $\delta{=}0.1$ & $\delta{=}0.25$ \\",
         r"\midrule"]
srcs = [s for s in ("ollb1", "mteb") if s in set(ks.source)]
for n, src in enumerate(srcs):
    d = ks[ks.source == src]
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}, $|C|\approx{d.absC.mean():.0f}$}} \\")
    for sel, nm in SEL:
        cells = [nm]
        for opt in (False, True):
            for dl in DELTAS:
                r = d[(d.selector == sel) & (d.optimistic_reference.astype(bool) == opt) & (d.delta == dl)]
                assert len(r) == 1, (src, sel, opt, dl)
                cells.append(cell(r.iloc[0]))
        lines.append(" & ".join(cells) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(f"{out}/T3_kstar.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(out, "T3_kstar", "tab3_kstar.py", [p1])
