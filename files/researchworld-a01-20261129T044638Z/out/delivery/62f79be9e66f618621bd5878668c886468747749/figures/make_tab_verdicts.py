"""Table 3 (tab_verdicts): one row per pre-registered check (R1-R5) and the post hoc R6, own-leader mode, three boards; five rule columns per board
(median, min, Borda, plurality, Copeland) where a check is per rule, one merged cell where it is per board.
Inputs (results/summary): r1_verdicts_by_B.csv, r2_dominance.csv, r3_gap_sufficiency.csv, e2_{helm,olb}_subsets/r4_slope*.csv,
r5_agreement.csv, r6a_closed_form_check.csv, r6c_Bx_vs_Bplaus.csv (rows a, b), r6e_count_vs_mean_at_Bplaus.csv (row c).  Verdict letters: R1 S supported / P partial / F failed (Brief thresholds);
R6(c) Y yes / P partly / N no.  Values are printed as the CSVs give them; only R3 values below -10 are capped for width."""
import os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); SUM = os.environ.get("RESULTS_DIR", f"{HERE}/../results") + "/summary"
BO = ["helm", "olb_norm", "olb_sub"]
R4 = ["median", "min", "borda", "plural", "copeland"]   # column order within each board
HEAD = ["med.", "min", "Bor.", "plur.", "Cop."]


def f2(x): return f"{x:.2f}".replace("-", "$-$")
def sg(x): return (f"{x:+.2f}").replace("-", "$-$").replace("+", "$+$")
def sup(v): return f"\\textsuperscript{{{v}}}"


rows = []   # (kind, text) kind: 'desc' full-width line, 'cells' label + 12 cells, 'merged' label + 3 merged cells
def desc(t): rows.append(("desc", t))
def per_rule(label, vals):  rows.append(("cells", label, vals))
def per_board(label, vals): rows.append(("merged", label, vals))


# ---- R1
r1 = pd.read_csv(f"{SUM}/r1_verdicts_by_B.csv"); r1 = r1[r1["mode"] == "own"]
desc("\\textbf{R1} share of targets for which the rule needs strictly more breadth than the mean family; S/P/F = supported/partial/failed")
for tag, lab in (("B0", "$B=B_0$"), ("8xB0", "$B=8B_0$"), ("free", "free caps")):
    cells = []
    for b in BO:
        x = r1[r1.board == b].set_index("rule")
        for r in R4:
            v = {"supported": "S", "partial": "P", "failed": "F"}[x.loc[r, f"verdict_{tag}"]]
            cells.append(f2(x.loc[r, f"share_more_{tag}"]) + sup(v))
    per_rule(lab, cells)
# ---- R2
r2 = pd.read_csv(f"{SUM}/r2_dominance.csv"); cells = []
desc("\\textbf{R2} no rule is cheapest in depth for $\\ge90\\%$ of targets: largest share of targets, and its rule")
NM = {"plural": "plurality", "copeland": "Copeland", "borda": "Borda", "zmean": "z-mean", "geo": "geometric"}
for b in BO:
    x = r2[r2.board == b].sort_values("share_lowest", ascending=False).iloc[0]
    cells.append(f"{f2(x.share_lowest)} ({NM.get(x.rule, x.rule)})")
per_board("not refuted", cells)
# ---- R3
r3 = pd.read_csv(f"{SUM}/r3_gap_sufficiency.csv"); r3 = r3[r3.fit_board != r3.eval_board]
desc("\\textbf{R3} held-out $R^2$ of log price from the gap alone, fit on another board (target $\\ge0.9$)")
cells = []
for b in BO:
    for r in R4:
        v = r3[(r3.eval_board == b) & (r3.rule == r)].r2.median()
        cells.append(("$<{-}10$" if v < -10 else f2(v)))
per_rule("median, fit boards", cells)
per_board("mean, worst fit", [f2(r3[(r3.eval_board == b) & (r3.rule == "mean")].r2.min()) for b in BO])
# ---- R4
hf = pd.read_csv(f"{SUM}/e2_helm_subsets/r4_slope.csv"); hb = pd.read_csv(f"{SUM}/e2_helm_subsets/r4_slope_at_B.csv")
of = pd.read_csv(f"{SUM}/e2_olb_subsets/r4_slope.csv"); ob = pd.read_csv(f"{SUM}/e2_olb_subsets/r4_slope_at_B.csv")


def slope_cell(d, grp, B=None):
    s = d[(d.group == grp) & (d.B == B)] if B is not None else d[d.group == grp]
    if s.empty: return "n/a"
    s = s.iloc[0]; sl = s.slope if B is not None else s.slope_logratio_per_logm
    return f"{sg(sl)} [{sg(s.lo)}, {sg(s.hi)}]"
desc("\\textbf{R4} slope of the breadth ratio (median-type / mean family) on $\\log m$, 95\\% CI (refuted if the CI contains 0)")
for lab, B in (("free caps", None), ("$B=2$", 2), ("$B=20$", 20)):
    per_board(lab, [slope_cell(hf if B is None else hb, "median_type", B), "n/a", slope_cell(of if B is None else ob, "median_type", B)])
# ---- R5
r5 = pd.read_csv(f"{SUM}/r5_agreement.csv")
desc("\\textbf{R5} price in points vs $\\sigma$, headroom, quadratic units: Kendall $\\tau$ and sign agreement of rule-vs-mean, ranges over rules")
per_board("$\\tau$", [f"{r5[r5.board == b].tau_vs_points.min():.2f}--{r5[r5.board == b].tau_vs_points.max():.2f}" for b in BO])
per_board("sign agreement", [f"{r5[r5.board == b].sign_agreement.min():.2f}--{r5[r5.board == b].sign_agreement.max():.2f}" for b in BO])
# ---- R6
r6a = pd.read_csv(f"{SUM}/r6a_closed_form_check.csv"); r6a = r6a[r6a["mode"] == "own"].set_index("board")
r6 = pd.read_csv(f"{SUM}/r6c_Bx_vs_Bplaus.csv"); r6 = r6[r6["mode"] == "own"]
r6e = pd.read_csv(f"{SUM}/r6e_count_vs_mean_at_Bplaus.csv"); r6e = r6e[r6e["mode"] == "own"]
desc("\\textbf{R6}$^\\dagger$ post hoc: (a) closed form = solver; (b) $B_x$ with free-cap breadth; (c) count rule feasible and fewer tasks than the mean at $B_\\mathrm{plaus}$")
per_board("(a) matched cells", [f"{int(r6a.loc[b].matched)}/{int(r6a.loc[b].cells)}" for b in BO])
cells = []
for b in BO:
    x = r6[(r6.board == b) & (r6.bucket == "all")].set_index("count_rule")
    for r in R4:
        if r == "borda": cells.append("--"); continue
        v = x.loc[r].median_Bx_over_B0
        cells.append((f"{v:.1f}" + ("$^*$" if x.loc[r].share_Bx_never > 0.5 else "")) if np.isfinite(v) else "never")
per_rule("(b) $B_x/B_0$, median", cells)
for bucket, lab in (("all", "(c) all parents"), (">30B", "(c) parents $>30$B")):
    cells = []
    for b in BO:
        x = r6e[(r6e.board == b) & (r6e.bucket == bucket)].set_index("count_rule")
        for r in R4:
            if r == "borda": cells.append("--"); continue
            s = x.loc[r].share_count_fewer_at_Bplaus
            cells.append(f2(s) + sup("Y" if s >= 0.8 else "P" if s >= 0.5 else "N"))
    per_rule(lab, cells)

out = ["{\\scriptsize\\setlength{\\tabcolsep}{1.2pt}", "\\begin{tabular}{@{}lccccc@{\\hspace{3pt}}ccccc@{\\hspace{3pt}}ccccc@{}}", "\\toprule",
       " & " + " & ".join(f"\\multicolumn{{5}}{{c}}{{{n}}}" for n in ("HELM ($m{=}57$)", "OLB-6 ($m{=}6$)", "OLB-40 ($m{\\approx}40$)")) + " \\\\",
       "\\cmidrule(lr){2-6}\\cmidrule(lr){7-11}\\cmidrule(lr){12-16}",
       " & " + " & ".join(HEAD * 3) + " \\\\", "\\midrule"]
first = True
for row in rows:
    if row[0] == "desc":
        if not first: out.append("\\addlinespace[2pt]")
        out.append(f"\\multicolumn{{16}}{{@{{}}l}}{{{row[1]}}} \\\\"); first = False
    elif row[0] == "cells":
        out.append(f"\\hspace{{0.5em}}{row[1]} & " + " & ".join(row[2]) + " \\\\")
    else:
        out.append(f"\\hspace{{0.5em}}{row[1]} & " + " & ".join(f"\\multicolumn{{5}}{{c}}{{{c}}}" for c in row[2]) + " \\\\")
out += ["\\bottomrule", "\\end{tabular}}"]
open(f"{HERE}/../tables/tab_verdicts.tex", "w").write("\n".join(out) + "\n")
