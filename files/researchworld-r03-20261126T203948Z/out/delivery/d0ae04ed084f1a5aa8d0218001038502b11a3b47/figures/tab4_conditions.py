"""Tab 4 (appendix, C3): numbers behind Fig 5. Error / F_hist at k = 3, 5, 10 per condition, greedy A selection, PPCA inference.

Reads results/conditions.csv (greedyA, ppca; one row per matrix x axis x level x k): mean error divided by floor_hist and the
95% family-clustered bootstrap CI divided by the same floor. Levels that repeat the baseline (overlap random_0.0,
granularity random20_all_columns: same rows as the family split) are not repeated: the baseline is the `leave-family-out` row. Synthetic
rows (rank, noise) are random selection with the known-model PPCA (`ppca_known`) and are listed apart.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

a = common.parse(__doc__)
c = common.load(a.results, "conditions.csv")
prelim = common.require_final(a.results, ["conditions.csv"], a.preliminary)
KS = [3, 5, 10]
MN = {"block60": "MTEB block60", "block40": "MTEB block40", "eng_v2": "MTEB(eng,v2)", "helm_mmlu": "HELM-MMLU"}
AX = {"split": "split", "overlap": "history missing", "control": "negative control", "granularity": "target set"}
LV = {"family": "leave-family-out", "random_lomo": "random LOMO", "temporal": "temporal", "org": "leave-org-out",
      "permuted_columns": "permuted columns", "rank1_noise": "rank-1 + noise", "random_0.3": "30\\% random", "random_0.5": "50\\% random",
      "random_0.7": "70\\% random", "score_0.5": "50\\% score-dep.", "random20_all_columns": "random 20\\% of columns"}


def ratio(r):
    f = r.floor_hist
    return f"{r.err_mean / f:.2f} ({r.ci_lo / f:.2f},{r.ci_hi / f:.2f})"


def row(d, lab):
    cells = []
    for k in KS:
        r = d[d.k == k]
        cells.append(ratio(r.iloc[0]) if len(r) else "--")
    return f"{lab} & " + " & ".join(cells) + r" \\"


L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{ll" + "c" * len(KS) + "}", r"\toprule",
     r"Condition & Level & " + " & ".join(f"$k={k}$" for k in KS) + r" \\"]
real = c[(c.selection == "greedyA") & (c.inference == "ppca") & c.matrix.isin(MN)]
for m in MN:
    d = real[real.matrix == m]
    L += [r"\midrule", rf"\multicolumn{{{2 + len(KS)}}}{{l}}{{\textit{{{MN[m]}}}}} \\"]
    for ax in AX:
        sub = d[d.condition_axis == ax]
        levels = []
        for lev in dict.fromkeys(sub.level):
            if lev in ("random_0.0", "random20_all_columns"):
                continue
            levels.append(lev)
        cats = [l for l in levels if l.startswith("category:")]
        order = [l for l in levels if not l.startswith("category:")] + cats
        for n, lev in enumerate(order):
            lab = LV.get(lev, lev.replace("category:", "category: ").replace("_", " "))
            L.append(row(sub[sub.level == lev], (AX[ax] if n == 0 else "") + " & " + lab))
syn = c[c.matrix.str.startswith("synthetic")]
L += [r"\midrule", rf"\multicolumn{{{2 + len(KS)}}}{{l}}{{\textit{{synthetic, random selection, known-model PPCA}}}} \\"]
for (mm, ax, lev), d in syn.groupby(["matrix", "condition_axis", "level"], sort=False):
    L.append(row(d, mm.replace("synthetic_", "") + " & " + {"rank": "rank ", "noise": "noise "}[ax] + lev.replace("sigma2", "$\\sigma^2$")))
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
os.makedirs(a.outdir, exist_ok=True)
open(os.path.join(a.outdir, "tab4_conditions.tex"), "w").write(("% PRELIMINARY\n" if prelim else "") + "\n".join(L) + "\n")
open(os.path.join(a.outdir, "tab4_conditions.md"), "w").write(
    "Tab A4 proposed caption: Error divided by the history floor F_hist at k = 3, 5, 10 benchmarks run (greedy A selection, PPCA inference, mean over test models, "
    "selection draws and target-set draws) with 95% family-clustered bootstrap CIs, for every condition of Fig 5 and the further matrices; the floor is the condition's own "
    "(conditions.csv `floor_hist`). Target-set rows hold out a whole task category as the target. Synthetic rows: random selection and PPCA with the known factor model, "
    "so their level is not comparable with the real rows. The leave-family-out row is the baseline of the missingness and target-set rows of the same matrix.\n")
common.provenance(a.results, a.outdir, "tab4_conditions", ["conditions.csv"])
