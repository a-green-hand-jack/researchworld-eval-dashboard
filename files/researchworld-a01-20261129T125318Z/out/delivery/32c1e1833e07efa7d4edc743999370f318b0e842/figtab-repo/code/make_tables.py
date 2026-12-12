"""Tables 1-3 as LaTeX fragments (\\input inside a table environment; needs booktabs).
Table 1: the 13 rules, influence class, price shape, exact method for breadth and depth (code/invest.py, results/solver_exactness.md).
Table 2: boards, snapshots, m, N, targets, noise model (sizes read from the grids).
Table 3: verdicts of the pre-registered tests H1-H5 (experiment-repo: R1-R5), every number computed from results/tables/*.csv.
   python code/make_tables.py --results <results dir> --out tables"""
import numpy as np, pandas as pd
from figcommon import *

A = args(__doc__)
RES = pathlib.Path(A.results); T = RES / "tables"
def RP(w): return ">{\\raggedright\\arraybackslash}p{%s\\linewidth}" % w
HEAD = "\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}\\renewcommand{\\arraystretch}{1.08}\n"
TAIL = "\\endgroup\n"

def write(name, body, tabcolsep=3):
    out = pathlib.Path(A.out); out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(HEAD.replace("{3pt}", "{%gpt}" % tabcolsep) + body + TAIL); print("wrote", out / name)

# ---------------------------------------------------------------- Table 1
def table1():
    rows = [
        ("mean, geometric mean, harmonic mean",
         "Cardinal; additive after a monotone transform. Breadth: fewest tasks, largest gain first, to close the gap. Depth: gap$\\times m$ for the mean however it is spread, water-filling (lowest scores first) for the others.",
         "breadth: greedy, exact; depth: closed form / water-filling, exact"),
        ("quadratic mean",
         "Cardinal; additive after a convex transform. Breadth: fewest tasks, largest transformed gain first.", "breadth: greedy, exact; depth: not solved"),
        ("$r$-th largest task score (median, quartiles)",
         "Order statistic. Breadth: $r-a$ tasks, with $a$ tasks already above the rival's level. Depth: the $r-a$ smallest shortfalls.",
         "closed form, exact for both"),
        ("min, max",
         "Order statistic, $r=m$ and $r=1$. Min: every task below the rival's minimum must be lifted, depth = the summed shortfalls. Max: one task must be lifted above the best rival score, depth = the smallest single shortfall.", "closed form, exact for both"),
        ("Borda (mean rank)", "Additive over tasks, rank-based: per-task influence bounded by the number of rivals passed.", "MILP, exact for both (60\\,s limit)"),
        ("plurality of task wins", "Coupled, all-or-nothing per task: a task counts only if the target becomes its unique best.", "MILP, exact for both (60\\,s limit)"),
        ("Copeland (pairwise majority)", "Coupled across tasks: a rival is beaten only on more than half the tasks, so choices interact.", "MILP, exact for both (60\\,s limit)"),
        ("Condorcet winner first", "Coupled across tasks: first only if every rival is beaten on more than half the tasks.", "MILP, exact for both (60\\,s limit)"),
    ]
    b = ("\\begin{tabular}{@{}" + RP(0.2) + RP(0.56) + RP(0.2) + "@{}}\n\\toprule\n"
         "Rule & Influence class and shape of the price & Solver \\\\\n\\midrule\n")
    b += " \\\\\n".join(" & ".join(r) for r in rows) + " \\\\\n\\bottomrule\n\\end{tabular}\n"
    write("table1_rules.tex", b)

# ---------------------------------------------------------------- Table 2
def table2():
    info = {
        "helm57":   ("HELM MMLU, release v1.13.0 (2025-01-10)", "all 79 models", "binomial, from item counts"),
        "ollfine":  ("OLLB results, commit aa81ecc (2025-03-15)", "top 100 by mean, merged and flagged removed", "none (task resampling)"),
        "ollbbh24": ("OLLB results, commit aa81ecc", "top 100 by mean, merged and flagged removed", "none (task resampling)"),
        "oll6raw":  ("OLLB contents, commit 9c09a7c (2025-03-20)", "top 100 by mean, merged and flagged removed", "none (task resampling)"),
    }
    b = ("\\begin{tabular}{@{}l" + RP(0.28) + "rr" + RP(0.2) + RP(0.14) + "@{}}\n\\toprule\n"
         "Board & Snapshot & $m$ & Models & Universe & Score noise \\\\\n\\midrule\n")
    for k in ["helm57", "ollfine", "ollbbh24", "oll6raw"]:
        g = pd.read_csv(RES / BOARDS[k][2], usecols=["N", "m"]).iloc[0]
        s, u, nz = info[k]
        b += f"{BOARDS[k][0]} & {s} & {int(g.m)} & {int(g.N)} & {u} & {nz} \\\\\n"
    b += "\\bottomrule\n\\end{tabular}\n"
    write("table2_boards.tex", b)

# ---------------------------------------------------------------- Table 3
BK = ["helm57", "ollfine", "ollbbh24", "oll6raw"]
def table3():
    r1 = pd.read_csv(T / "R1_breadth_vs_mean.csv"); r2 = pd.read_csv(T / "R2_cheapest_in_depth.csv")
    r3 = pd.read_csv(T / "R3_heldout_predictors.csv"); r4 = pd.read_csv(T / "R4_slope_vs_m.csv"); r5 = pd.read_csv(T / "R5_unit_robustness.csv")
    L = []
    def row(test, label, cells, verdict):
        L.append(f"{test} & {label} & " + " & ".join(cells) + f" & {verdict} \\\\")
    # R1 at the registered conditions: the smallest grid budget B >= B_ref (the mean rule's median B*) and the top-1 cap;
    # cell = share p of targets needing more breadth than the mean at (B_ref / top-1), superscript = verdict
    first = True
    for rule, nm in (("median", "median"), ("plurality", "plurality"), ("copeland", "Copeland")):
        cells = []
        for b in BK:
            g = r1[(r1.board == b) & (r1.rule == rule)]
            num = g[g.B != "top1"].copy(); num["Bn"] = num.B.astype(float)
            ref = num[num.at_or_above_Bref]; ref = ref[ref.Bn == ref.Bn.min()]
            parts = []
            for r in list(ref.itertuples()) + list(g[g.B == "top1"].itertuples()):
                parts.append(f"{r.p_more_breadth:.2f}$^{{\\text{{\\footnotesize {r.verdict[0]}}}}}$")
            cells.append("/".join(parts) if len(parts) == 2 else "--")
        row("H1" if first else "", nm, cells, "failed" if first else ""); first = False
    # R2: rule with the largest share of cheapest-depth targets at the top-1 cap
    top = r2[r2.cap == "('top', 1)"]; cells = []
    for b in BK:
        g = top[top.board == b]; w = g.loc[g.share_cheapest_depth.idxmax()]
        cells.append(f"{STYLE.get(w.rule, dict(label=w.rule))['label'].replace('percentile', 'pct.')} {w.share_cheapest_depth:.2f}")
    assert (top.groupby("board").share_cheapest_depth.max() < 0.9).all()
    row("H2", "least depth (dominance: 0.90)", cells, "survives")
    # R3: held-out R^2 of the gap alone; median over the eight rules other than the mean (mean = 1 by identity)
    cells = []
    for b in BK:
        g = r3[(r3.model == "gap") & (r3.test == b) & (r3.rule != "mean")]
        cells.append(f"{g.r2_test.median():.2f}".replace("-", "$-$") if len(g) else "--")
    row("H3", "$R^{\\text{\\footnotesize 2}}$, gap alone (median of 8 rules)", cells, "mean only")
    # R4: slope signs over (rule, B)
    cells = []
    for b in BK:
        g = r4[r4.board == b]
        cells.append("--" if g.empty else "/".join(str(int(x)) for x in ((g.lo > 0).sum(), ((g.lo <= 0) & (g.hi >= 0)).sum(), (g.hi < 0).sum())))
    row("H4", "slope on $\\log m$: $+$/0/$-$ (of 18)", cells, "mixed")
    # R5: Kendall tau between units
    k = r5[r5.kind == "tau_of_median_Bstar_orderings"]; cells = []
    for b in BK:
        g = k[k.board == b].value; cells.append(f"{g.min():.2f}..{g.max():.2f}".replace("-", "$-$"))
    row("H5", "Kendall $\\tau$ between units (range)", cells, "unit-dependent")
    b = ("\\begin{tabular}{@{}llrrrrl@{}}\n\\toprule\n"
         "Test & Quantity & HELM & OLLB sub-tasks & OLLB BBH & OLLB bench. & Verdict \\\\\n\\midrule\n")
    b = b.replace("llrrrrl", "l" + RP(0.27) + "cccc" + "l")
    b += "\n".join(L).replace("H2 &", "\\addlinespace[2pt] H2 &").replace("H3 &", "\\addlinespace[2pt] H3 &").replace("H4 &", "\\addlinespace[2pt] H4 &").replace("H5 &", "\\addlinespace[2pt] H5 &")
    b += "\n\\bottomrule\n\\end{tabular}\n"
    write("table3_verdicts.tex", b, tabcolsep=2)

# ---------------------------------------------------------------- Appendix tables
RULE_ORDER = ["mean", "geo", "borda", "copeland", "plurality", "q25", "median", "q75", "min"]
def tableA_e5():
    """E5: breadth of three naive developers relative to the optimal plan (top-1 cap, median over feasible targets)."""
    e = pd.read_csv(T / "E5_naive_vs_optimal.csv"); e = e[e.cap == "('top', 1)"]
    bs = ["helm57", "ollfine"]
    b = ("\\begin{tabular}{@{}l" + "rrrr" * len(bs) + "@{}}\n\\toprule\n"
         + " & " + " & ".join("\\multicolumn{4}{c}{%s}" % BOARDS[x][0] for x in bs) + " \\\\\n"
         + "".join("\\cmidrule(lr){%d-%d}" % (2 + 4 * i, 5 + 4 * i) for i in range(len(bs))) + "\n"
         + "Rule" + " & $k^*$ & random & hardest & greedy" * len(bs) + " \\\\\n\\midrule\n")
    for r in RULE_ORDER:
        cells = []
        for x in bs:
            v = e[(e.dataset == x) & (e.rule == r)]
            if v.empty: cells += ["--"] * 4; continue
            v = v.iloc[0]
            cells += [f"{v.k_opt_median:g}", f"{v.k_random_median_ratio_to_opt:.2f}", f"{v.k_weakest_median_ratio_to_opt:.2f}", f"{v.k_greedy_median_ratio_to_opt:.2f}"]
        b += STYLE[r]["label"] + " & " + " & ".join(cells) + " \\\\\n"
    b += "\\bottomrule\n\\end{tabular}\n"
    write("tableA_e5_naive.tex", b)

def tableA_t9():
    """T9: size-matched cap (best score among models no larger than the target) against the unrestricted top-1 cap."""
    t = pd.read_csv(T / "T9_size_matched.csv")
    bs = ["ollfine", "ollbbh24", "oll6raw"]
    b = ("\\begin{tabular}{@{}l" + "rr" * len(bs) + "@{}}\n\\toprule\n"
         + " & " + " & ".join("\\multicolumn{2}{c}{%s ($m=%d$)}" % (BOARDS[x][0], BOARDS[x][1]) for x in bs) + " \\\\\n"
         + "".join("\\cmidrule(lr){%d-%d}" % (2 + 2 * i, 3 + 2 * i) for i in range(len(bs))) + "\n"
         + "Rule" + " & feasible & more breadth" * len(bs) + " \\\\\n\\midrule\n")
    for r in RULE_ORDER:
        cells = []
        for x in bs:
            v = t[(t.dataset == x) & (t.rule == r)]
            if v.empty: cells += ["--"] * 2; continue
            v = v.iloc[0]
            cells += [f"{v.feasible_size_matched:.2f}", f"{v.more_breadth_by_size_cap:.2f}"]
        b += STYLE[r]["label"] + " & " + " & ".join(cells) + " \\\\\n"
    b += "\\bottomrule\n\\end{tabular}\n"
    write("tableA_size_matched.tex", b)

RULES13 = [("mean", "mean"), ("geo", "geometric mean"), ("harmonic", "harmonic mean"), ("quad", "quadratic mean"), ("min", "min"), ("q25", "25th percentile"),
           ("median", "median"), ("q75", "75th percentile"), ("max", "max"), ("borda", "Borda"), ("plurality", "plurality"), ("copeland", "Copeland"),
           ("condorcet", "Condorcet first")]
def tableA_all():
    """All 13 rules, top-1 cap, the 30 targets ranked 2-31 by the mean on each board (the target set of the paper; T1/T3 hold another set of 9 targets and
    are not used): share of targets with first place feasible, median breadth fraction K*/m and median depth per task D*/m in points, medians over the
    feasible targets with a solved depth (quadratic mean: depth not solved; cells that reached the solver's time limit are left out). From the grids."""
    bs = ["helm57", "ollfine", "ollbbh24", "oll6raw"]
    SHORT = {"helm57": "HELM", "ollfine": "OLLB sub-tasks", "ollbbh24": "OLLB BBH", "oll6raw": "OLLB bench."}   # (number of tasks m)
    G = {x: load_grid(A.results, x) for x in bs}
    b = ("\\begin{tabular}{@{}l" + "@{\\hskip 12pt}".join(["rrr"] * len(bs)) + "@{}}\n\\toprule\n"
         + " & " + " & ".join("\\multicolumn{3}{c}{%s (%d)}" % (SHORT[x], BOARDS[x][1]) for x in bs) + " \\\\\n"
         + "".join("\\cmidrule(lr){%d-%d}" % (2 + 3 * i, 4 + 3 * i) for i in range(len(bs))) + "\n"
         + "Rule" + " & feas. & $K^*/m$ & $D^*/m$" * len(bs) + " \\\\\n\\midrule\n")
    for r, nm in RULES13:
        cells = []
        for x in bs:
            g = G[x]; g = g[(g.cap == "('top', 1)") & (g.rule == r)]; m = BOARDS[x][1]
            assert g.target.nunique() == 30, (x, r, g.target.nunique())
            fin = np.isfinite(g.k); feas = fin.mean()
            br = f"{np.median(g.k[fin] / m):.2f}" if fin.any() else "--"
            if r == "quad": dp = "n/a"
            else:
                dd = g.d[np.isfinite(g.d)]
                dp = f"{100 * np.median(dd) / m:.2f}" if len(dd) else "--"
            cells += [f"{feas:.2f}", br, dp]
        b += nm + " & " + " & ".join(cells) + " \\\\\n"
    b += "\\bottomrule\n\\end{tabular}\n"
    write("tableA_all_rules.tex", b, tabcolsep=2)

if __name__ == "__main__":
    table1(); table2(); table3(); tableA_e5(); tableA_t9(); tableA_all()
