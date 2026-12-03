"""T2: history and score conditions (second grid), per source.
Run: python3 tab2_history.py <results_dir> <outdir>
Reads curves.csv (main run, cond == lofo), cond_curves.csv (E by condition), cond_h4.csv (D_cond, Delta_sel_main,
D_cond - Delta_sel_main, paired with the main run), cond_kstar.csv (k*(0.1), same-predictor reference) and kstar.csv
(main-run k*). All entries: factor predictor; random, greedy A-optimal ('greedyA') and all of C ('all').
Writes <outdir>/T2_history.tex (booktabs tabular fragment; \\scriptsize, 7 pt at 10 pt body).
Rows are printed for the conditions present in the files (OLLB-v1 rows appear as its second grid completes).
"""
import sys
import pandas as pd
import common

R, out = sys.argv[1], sys.argv[2]
cur, p1 = common.load(R, "curves.csv"); cur = common.norm_source(cur)
cc, p2 = common.load(R, "cond_curves.csv")
h4, p3 = common.load(R, "cond_h4.csv")
ck, p4 = common.load(R, "cond_kstar.csv")
ks, p5 = common.load(R, "kstar.csv"); ks = common.norm_source(ks)
NAME = {"size50": r"rows kept $50\%$", "size25": r"rows kept $25\%$", "dens50": r"entries kept $50\%$",
        "dens25": r"entries kept $25\%$", "mnar": "MNAR low scores"}
f2 = lambda x: f"{x:.2f}"
f3 = lambda x: f"{x:.3f}".replace("-0.000", "0.000").replace("-", "$-$")   # loss and gain: 3 decimals (OLLB-v1 effects are of order 0.001)
ci = lambda e, lo, hi, bold=False: (r"\textbf{" + f3(e) + "}" if bold else f3(e)) + f" [{f3(lo)}, {f3(hi)}]"
def kfmt(v, absC):
    return r"$|C|$" if v >= absC - 0.5 else f"{int(round(v))}"
def kci(e, lo, hi, absC):
    return kfmt(e, absC) + " [" + kfmt(lo, absC) + ", " + kfmt(hi, absC) + "]"

def E(d, sel, k):
    r = d[(d.selector == sel) & (d.predictor == "factor") & (d.k == k)]
    assert len(r) == 1, (sel, k, len(r)); return r.iloc[0]

lines = [r"\begingroup\scriptsize\setlength{\tabcolsep}{3.5pt}",
         r"\begin{tabular}{@{}lccccccc@{}}", r"\toprule",
         r"& \multicolumn{4}{c}{error $E$} & \multicolumn{2}{c}{loss $D$ (main row: gain $\Delta$)} & \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-7}",
         r"condition & rand.\ 16 & greedy 4 & greedy 16 & all $C$ & $k{=}4$ & $k{=}16$ & $k^*(0.1)$ \\",
         r"\midrule"]
notes = {}
srcs = [s for s in ("ollb1", "mteb") if s in set(cc.source)]
for n, src in enumerate(srcs):
    m = cur[(cur.source == src) & (cur.cond == "lofo")]
    mk = ks[(ks.source == src) & (ks.cond == "lofo") & (ks.selector == "greedyA") & (ks.predictor == "factor") &
            (ks.delta == 0.1) & (~ks.optimistic_reference.astype(bool))].iloc[0]
    h = h4[h4.source == src]
    absC = float(m[(m.selector == "all")].n_C.iloc[0])
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{8}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}, $|C|\approx{absC:.0f}$}} \\")
    full = m[(m.selector == "all") & (m.predictor == "factor")].iloc[0].E
    # gain of design in the main run: E(random) - E(greedyA), paired CI (cond_h4 Delta_sel_main, same value in every cond)
    gains = {}
    conds_here = [c for c in NAME if c in set(h.cond)]
    for k in (4, 16):
        g = h[(h.quantity == "Delta_sel_main") & (h.k == k)]
        assert len(g) and g.value.nunique() == 1 and g.lo.nunique() == 1, "Delta_sel_main differs between conditions"
        gains[k] = g.iloc[0]
    # k* of the main run on the coarse grid of the second grid (point estimate only) for the caption
    grid = sorted(cc[(cc.source == src) & (cc.selector == "greedyA") & (cc.predictor == "factor")].k.unique())   # k grid of the second-grid runs
    cg = m[(m.selector == "greedyA") & (m.predictor == "factor") & (m.k.isin(grid))].set_index("k").E
    assert list(cg.index) == grid, (src, grid, list(cg.index))
    kcoarse = min([k for k in grid if cg[k] <= 1.1 * full] + [absC])
    notes[src] = dict(kcoarse=float(kcoarse), kmain=float(mk.kstar))
    lines.append(" & ".join(["main run", f2(E(m, "random", 16).E), f2(E(m, "greedyA", 4).E), f2(E(m, "greedyA", 16).E), f2(full),
                             "$\\Delta$ " + ci(gains[4].value, gains[4].lo, gains[4].hi), "$\\Delta$ " + ci(gains[16].value, gains[16].lo, gains[16].hi),
                             kci(mk.kstar, mk.lo, mk.hi, absC) + r"$^\dagger$"]) + r" \\")
    for c in conds_here:
        d = cc[(cc.source == src) & (cc.cond == c)]
        a = d[(d.selector == "all") & (d.predictor == "factor")].iloc[0]
        cells = [NAME[c], f2(E(d, "random", 16).E), f2(E(d, "greedyA", 4).E), f2(E(d, "greedyA", 16).E), f2(a.E)]
        for k in (4, 16):
            D = h[(h.cond == c) & (h.k == k) & (h.quantity == "D_cond")].iloc[0]
            X = h[(h.cond == c) & (h.k == k) & (h.quantity == "D_cond - Delta_sel_main")].iloc[0]
            cells.append(ci(D.value, D.lo, D.hi, bold=X.lo > 0))
        q = ck[(ck.source == src) & (ck.cond == c) & (ck.selector == "greedyA") & (ck.predictor == "factor") & (ck.delta == 0.1)].iloc[0]
        cells.append(kci(q.kstar, q.lo, q.hi, q.absC))
        lines.append(" & ".join(cells) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(f"{out}/T2_history.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(out, "T2_history", "tab2_history.py", [p1, p2, p3, p4, p5])
import json
json.dump(notes, open(f"{out}/T2_history.notes.json", "w"))
