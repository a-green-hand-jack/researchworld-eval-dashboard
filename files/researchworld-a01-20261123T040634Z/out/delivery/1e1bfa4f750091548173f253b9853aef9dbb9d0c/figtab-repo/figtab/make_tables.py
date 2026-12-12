"""Tables 2 and 3 as booktabs fragments (\\footnotesize, >= 8 pt at print size).

usage: make_tables.py --results DIR --out DIR

Table 2 (`boards`): the boards, snapshot, m, N, noise source, target set.
Table 3 (`verdicts`, `units`): R1-R5 with statistic, CI, threshold and verdict as written in
the result file (the verdict word is copied, never set here), then the unit-robustness block.
Table 1 (rule classes) is typeset by `paper-repo` in the text; its size-limit facts come from
`solver_check` if it is moved here.
"""
import argparse
import json
import os
import re

import numpy as np
import pandas as pd

import common

ESC = {"_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#"}


def tex(x):
    if isinstance(x, float):
        return "--" if np.isnan(x) else f"{x:.3g}"
    s = "".join(ESC.get(c, c) for c in str(x))
    s = s.replace("R^2", "$R^2$").replace("tau", r"$\tau$").replace(">=", r"$\ge$").replace("<=", r"$\le$")
    return s.replace("CI>0", "CI $>0$").replace("and >0", "and $>0$")


def tabular(df, cols, heads, align):
    lines = [r"\begin{center}", r"\footnotesize", r"\begin{tabular}{@{}" + align + r"@{}}", r"\toprule",
             " & ".join(heads) + r"\\", r"\midrule"]
    for _, r in df.iterrows():
        lines.append(" & ".join(tex(r[c]) for c in cols) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    return "\n".join(lines)


def table2(res, out):
    """Compact: board, snapshot date, m, N, targets. Snapshot commit and noise source go to the
    text and appendix (long strings in `boards`), so the table fits the half-width budget."""
    b, p = common.load(res, "boards")
    cols = [c for c in ["board", "date", "m", "N", "n_targets"] if c in b]
    heads = {"board": "Board", "date": "Snapshot", "m": "$m$", "N": "$N$", "n_targets": "Targets"}
    b = b.copy()
    b["N"] = b["N"].astype(int)
    common.save_table(tabular(b, cols, [heads[c] for c in cols], "l" * len(cols)), out, "table2_boards", [p])


def ci(r):
    if pd.notna(r.get("ci_lo")) and pd.notna(r.get("ci_hi")):
        return f"[{r.ci_lo:.3g}, {r.ci_hi:.3g}]"
    return "--"


def fmt(x):
    return "--" if pd.isna(x) else f"{x:.2f}"


def ci_txt(r):
    return "--" if pd.isna(r.ci_lo) or pd.isna(r.ci_hi) else f"[{r.ci_lo:.2f}, {r.ci_hi:.2f}]"


def sg(x):
    """Three significant figures without exponent."""
    if pd.isna(x):
        return "--"
    return f"{x:.0f}" if abs(x) >= 100 else f"{x:.1f}" if abs(x) >= 10 else f"{x:.2f}"


def signed(x, d=2):
    s = f"{x:+.{d}f}"
    if float(s) == 0:
        s = f"{0:.{d}f}"
    return s.replace("-", "$-$")


BOARD = {"helm_mmlu": "HELM", "ollb_bench": "OLLB $m{=}6$", "ollb_bench_raw": "OLLB $m{=}6$", "ollb_sub": "OLLB $m{=}39$",
         "ollb (m=39 free vs m=6 bundled)": "OLLB (39 vs 6)", "helm_mmlu (random subsets)": "HELM subsets"}
RNAME = {"mean": "mean", "meanh": "mean", "zmean": "z-mean", "median": "median", "min": "min", "borda": "Borda",
         "plurality": "plurality", "copeland": "Copeland"}


def rn(s):
    return RNAME.get(s, s)


PRICE_BOARDS = [("helm_mmlu", "HELM"), ("ollb_bench", "OLLB $m{=}6$"), ("ollb_sub", "OLLB $m{=}39$")]
PRICE_RULES = [("Mean family", [("mean", "mean"), ("zmean", "z-mean")]),
               ("Median / min", [("median", "median"), ("min", "min")]),
               ("Rank rules", [("borda", "Borda"), ("plurality", "plurality"), ("copeland", "Copeland")])]


def table_price(res, out):
    """Price of first place per rule and board, with no per-task cap (the ceiling run, B = 100) and the
    share of targets that have a plan at B = 10 points. Targets: `common.eligible` (as `headline.json`).
    Rows marked with a dagger had MILP instances stopped before optimality (`headline.json: solver_gaps`)."""
    pr, pp = common.load(res, "price")
    pr = pr[(pr.unit == "points") & (pr.incumbent == "own")]
    t30, el = common.top30(pr), common.eligible(pr)
    hl = json.load(open(os.path.join(res, "headline.json")))
    gaps = {(g["board"], g["rule"]): g for g in hl["solver_gaps"]}
    head = {(h["board"], h["rule"]): h for h in hl["price_top30_own_ceilings"]}
    L = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
         r"\begin{tabular}{@{}l" + "rrrr" * 3 + r"@{}}", r"\toprule",
         " & " + " & ".join(r"\multicolumn{4}{c}{" + t + "}" for _, t in PRICE_BOARDS) + r"\\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(lr){10-13}",
         "Rule" + " & depth & $k/m$ & mult. & feas." * 3 + r"\\", r"\midrule"]
    open_gap = []
    for gname, rules in PRICE_RULES:
        L.append(r"\multicolumn{13}{@{}l}{\emph{" + gname + r"}}\\")
        for r, lab in rules:
            cells = []
            for b, _ in PRICE_BOARDS:
                c, e = t30[(t30.board == b) & (t30.rule == r)], el[(el.board == b) & (el.rule == r)]
                d = e[e.B == 100].depth_star.median()
                ceil = c[c.B == 100]
                km = (ceil.k_star / ceil.m).where(ceil.feasible).median()
                mult = ceil.targeting_mult.replace(np.inf, np.nan).median()
                f10 = e[e.B == 10].feasible_depth.mean()
                h = head[(b, r)]
                assert abs(d - h["median_depth_points"]) < 1e-6 * max(1, abs(d)), (b, r, d, h["median_depth_points"])
                assert abs(km - h["median_breadth_frac"]) < 1e-6 and abs(mult - h["median_targeting_mult"]) < 1e-6 * max(1, mult), (b, r)
                dag = ""
                if gaps.get((b, r), {}).get("n_gap_gt_1e4", 0) > 0:
                    dag = r"$^\dagger$"; open_gap.append((b, r, gaps[(b, r)]["max_opt_gap"]))
                cells += [sg(d) + dag, f"{km:.2f}", f"{mult:.1f}" if mult < 10 else f"{mult:.0f}", f"{f10:.2f}"]
            L.append(lab + " & " + " & ".join(cells) + r"\\")
    gmax = max(g for _, _, g in open_gap)
    L += [r"\bottomrule", r"\end{tabular}", r"\par\smallskip", r"\parbox{5.4in}{\footnotesize \emph{depth}: median least total boost (points) with no per-task cap, over the targets not already first under the rule; "
          r"\emph{$k/m$}: median breadth fraction of that plan; \emph{mult.}: cheapest uniform plan over the targeted one (both over all 30 targets, as in \texttt{headline.json}); "
          r"\emph{feas.}: share of the targets with a plan at $B{=}10$ points. "
          r"$^\dagger$\,MILP stopped before optimality on some instances (relative gap up to " + f"{gmax:.2f}" + r"): an upper bound on the price. "
          r"On OLLB $m{=}39$ the mean is the flat mean of the 39 sub-tasks (BBH carries 24/39 of the weight), not the official hierarchical mean.}", r"\end{center}"]
    common.save_table("\n".join(L), out, "table_price", [pp, os.path.join(res, "headline.json")])


def table_bundled(res, out):
    """Appendix table for `fig_bundled` (R9, post hoc): the price of a bundled plan over the free plan, same rule, OLLB m = 39.
    Ratio and interval are exp of `mean_log_ratio_realised` and its family-cluster interval (`r9b`)."""
    d, p = common.load(res, "r9b")
    rules = [("mean", "mean, flat"), ("meanh", "mean, hierarchical"), ("zmean", "z-mean"), ("median", "median"), ("min", "min"),
             ("plurality", "plurality"), ("copeland", "Copeland"), ("borda", "Borda$^\\dagger$")]
    L = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
         r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
         r"Rule & targets & families & ratio [95\% CI] & dearer & nominal ratio\\", r"\midrule"]
    rt = lambda x: f"{x:.1f}" if x >= 10 else f"{x:.2f}"
    for k, B in enumerate((5, 10, 20, 100)):
        L.append((r"\addlinespace[3pt]" if k else "") + r"\multicolumn{6}{@{}l}{\emph{$B=" + f"{B}" + r"$ points}}\\")
        for r, lab in rules:
            g = d[(d.rule == r) & (d.B == B)].iloc[0]
            if not np.isfinite(g.ratio_realised):
                L.append(f"{lab} & {int(g.n_paired)} & -- & -- & -- & --" + r"\\")
                continue
            ci = "" if g.n_clusters < 5 else f" [{rt(np.exp(g.ci_lo_realised))}, {rt(np.exp(g.ci_hi_realised))}]"
            L.append(f"{lab} & {int(g.n_paired)} & {int(g.n_clusters)} & {rt(g.ratio_realised)}{ci} & {g.share_bundled_dearer:.2f} & {rt(g.ratio_nominal)}" + r"\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\par\smallskip",
          r"\parbox{5.4in}{\footnotesize OLLB $m{=}39$, the 30 best-ranked targets (13 families); the rule is applied to all 39 sub-tasks. \emph{ratio}: geometric mean over targets of the least cost of a bundled plan (all sub-tasks of a benchmark raised by the same amount) over that of a free plan, costs in benchmark-mean points, with the cost of the bundled plan taken in the free unit; interval: 95\% cluster bootstrap over target families, omitted for fewer than five families. "
          r"\emph{dearer}: share of targets where the bundled plan costs more. \emph{nominal ratio}: the same with the bundled plan's nominal cost. \emph{targets}: targets with a plan under both, not already first, and without a tie-break-only margin. "
          r"At $B{=}5$ most targets have no plan (feasibility is the same under both plan types). $^\dagger$\,MILPs stopped at the time limit: the Borda ratio is an upper bound. Post hoc analysis (formulated after the first results).}", r"\end{center}"]
    common.save_table("\n".join(L), out, "table_bundled_full", [p])


def parse_slopes(detail):
    """'b=1,2,4 sigma slopes: 1:-0.166 [-0.198,-0.135], 2:... , 4:...' -> {b: (value, lo, hi)}"""
    import re
    return {float(m[0]): tuple(float(x) for x in m[1:]) for m in
            re.findall(r"(\d+):\s*(-?[\d.]+) \[(-?[\d.]+),\s*(-?[\d.]+)\]", detail)}


def vcell(v, lo, hi, d=2):
    return f"{signed(v, d)} [{signed(lo, d)}, {signed(hi, d)}]"


def table3(res, out):
    """Table 3 (R1-R5 verdicts), one row per test and board; values, CIs, thresholds and verdict words are
    copied from `verdicts` (R3 within board: the `R3-within` rows). The full rows go
    to `table3_verdicts_full`."""
    v, p = common.load(res, "verdicts")
    ROW = lambda a, b, c: " & ".join([a, b, c]) + r"\\"
    L = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\renewcommand{\arraystretch}{0.88}",
         r"\begin{tabular}{@{}p{1.95in}p{2.55in}p{0.75in}@{}}", r"\toprule",
         r"Test and board & Statistic [95\% CI] & Verdict\\", r"\midrule"]
    head = lambda R, txt, thr: L.extend([r"\addlinespace[2pt]"] * (R != "R1")) or L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{" + R + r"} " + txt + r" \emph{(threshold: " + tex(thr) + r")}}\\")
    # R1
    g = v[v.R == "R1"]
    head("R1", r"share of targets needing more breadth than the mean family; $\Delta k/m$: paired difference at the mean family's median smallest feasible cap", g.threshold.iloc[0])
    for _, r in g.iterrows():
        dm = float(r.detail.split("mean diff ")[1].split(",")[0])
        L.append(ROW(BOARD[r.board] + ": " + rn(r.rule.split(" vs ")[0]) + " vs " + rn(r.rule.split(" vs ")[1]), f"share {r.value:.2f}; $\\Delta k/m$ {signed(dm)} [{signed(r.ci_lo)}, {signed(r.ci_hi)}]", tex(r.verdict)))
    # R2
    g = v[v.R == "R2"]
    head("R2", r"largest share of targets where one rule has the lowest depth: range over $B\in\{2,5,10,20,\mathrm{none}\}$, both incumbents", g.threshold.iloc[0])
    for b, h in g.groupby("board", sort=False):
        who = [rn(x) for x in sorted(set(h.rule.str.replace("lowest-depth rule: ", "")))]
        L.append(ROW(BOARD[b] + ": " + ", ".join(who), f"{h.value.min():.2f} to {h.value.max():.2f}", tex("/".join(sorted(set(h.verdict))))))
    # R3
    g = v[v.R == "R3"]
    head("R3", r"held-out $R^2$ of log price on log gap at $B=100$; within board, leave-one-family-out", g.threshold.iloc[0])
    L.append(ROW("fit on one board, test on another", f"at most {g.value.max():.2f} for every rule and board pair", tex("/".join(sorted(set(g.verdict)))) + r"\textsuperscript{a}"))
    wi = v[(v.R == "R3-within") & v.statistic.str.contains("B=100")]
    for b, h in wi.groupby("board", sort=False):
        for verdict in ("failed", "supported", "partial"):
            x = h[h.verdict == verdict]
            if x.empty:
                continue
            x = x.sort_values("value", ascending=False)
            L.append(ROW(BOARD[b] + ": within board", ", ".join(f"{rn(r)} {signed(val)}" if val < 0 else f"{rn(r)} {val:.2f}" for r, val in zip(x.rule, x.value)), tex(verdict)))
    # R4
    g = v[v.R == "R4"]
    head("R4", r"median-type / mean-type breadth ratio: slope vs $\ln m$ (HELM), $m{=}39$ minus $m{=}6$ (OLLB); primary $b=2\sigma$", g.threshold.iloc[0])
    for _, r in g.iterrows():
        sl = parse_slopes(r.detail)
        L.append(ROW(BOARD[r.board], "$2\\sigma$: " + vcell(r.value, r.ci_lo, r.ci_hi), tex(r.verdict)))
        L.append(ROW("\\quad other caps", "$1\\sigma$ " + vcell(*sl[1.0]) + "; $4\\sigma$ " + vcell(*sl[4.0]), "--"))
    # R5
    g = v[v.R == "R5"]
    head("R5", r"min Kendall $\tau$ of the rule orderings across the four cost units, with the 5-point cap and without a cap", g.threshold.iloc[0])
    UN = {"points": "points", "sigma": "$\\sigma$", "headroom": "headroom", "convex2": "convex"}

    def cheaper(r):
        d = eval(r.detail.split("by unit: ")[1])
        no = [UN[k] for k in UN if not d[k]]
        return "all four units" if not no else "no unit" if len(no) == 4 else "all but " + ", ".join(no)
    for _, r in g.iterrows():
        capped = "(cap)" in r.rule
        L.append(ROW(BOARD[r.board] + (", cap" if capped else ", no cap"), f"$\\tau$ {r.value:.2f}; median-type cheaper: {cheaper(r)}", tex(r.verdict)))
    # R6-R9: post hoc, formulated after the first results; rows and verdict words from the file, once present
    g = v[v.R.isin(["R6", "R7", "R8", "R9"])]
    if len(g):
        L.append(r"\addlinespace[2pt]")
        L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{R6--R9} \emph{formulated after the first results (post hoc)}}\\")
        g6 = g[g.R == "R6"]
        if len(g6):
            Bof = lambda s: int(re.search(r"B=(\d+)", s).group(1))
            L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{R6} held-out $R^2$ of the log depth ratio from profile features at $B$ = 100, 20, 10 points; gain of the cheapest-rule prediction over majority \emph{(threshold: $R^2\ge0.5$ and gain CI $>0$)}}\\")
            for b, h in g6[g6.board != "all held-out boards"].groupby("board", sort=False):
                h = h.assign(Bv=h.statistic.map(Bof)).sort_values("Bv", ascending=False)
                m20 = h[h.Bv == 20].iloc[0]
                words = sorted(set(h.verdict))
                L.append(ROW(BOARD.get(b, tex(b)) + ": held-out", "$R^2$ " + ", ".join(signed(x) if x < 0 else f"{x:.2f}" for x in h.value) + f"; gain at $B$=20 [{m20.ci_lo:.2f}, {m20.ci_hi:.2f}]", tex("/".join(words))))
            al = g6[g6.board == "all held-out boards"].assign(Bv=lambda x: x.statistic.map(Bof)).sort_values("Bv", ascending=False)
            if len(al):
                L.append(ROW("all held-out boards", "boards with both parts: " + ", ".join(str(int(x)) for x in al.value) + f" of {g6.board.nunique() - 1}", tex("/".join(sorted(set(al.verdict))))))
        g7 = g[(g.R == "R7") & g.statistic.str.contains("own incumbent") & g.statistic.str.contains("sigma")]
        if len(g7):
            L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{R7} slope vs $\ln m$ of the median-type / mean-type ratio, HELM subsets, own incumbent \emph{(threshold: all six CIs inside $\pm0.05$)}}\\")
            sl = g7[g7.value.notna() & g7.ci_lo.notna()]
            ver = tex("/".join(sorted(set(g7[g7.ci_lo.isna()].verdict))))
            for bs in (1, 2, 4):
                kk = sl[sl.statistic.str.contains(f"b={bs} sigma")]
                a = kk[kk.statistic.str.contains("k over m")].iloc[0]
                d = kk[kk.statistic.str.contains("depth sigma")].iloc[0]
                L.append(ROW(f"${bs}\\sigma$", "$k/m$ " + vcell(a.value, a.ci_lo, a.ci_hi) + "; depth " + vcell(d.value, d.ci_lo, d.ci_hi), ver))
        g8 = g[g.R == "R8"]
        if len(g8):
            L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{R8} rank correlation of crossover budget with the mean family's headroom share, own incumbent: targets with a crossover; all targets (censored) \emph{(threshold: CI lower bound $\ge0.7$)}}\\")
            LBL = {"helm_mmlu": "HELM, full board ($m{=}57$)", "helm_mmlu (subsets)": "HELM subsets, worst $m$", "ollb_bench_raw": "OLLB $m{=}6$", "ollb_sub": "OLLB $m{=}39$"}
            for b, h in g8.groupby("board", sort=False):
                c = h[~h.statistic.str.contains("censored")].iloc[0]
                z = h[h.statistic.str.contains("censored")].iloc[0]
                L.append(ROW(LBL.get(b, tex(b)), vcell(c.value, c.ci_lo, c.ci_hi) + "; " + vcell(z.value, z.ci_lo, z.ci_hi), tex("/".join(sorted(set(h.verdict))))))
        g9 = g[g.R == "R9"]
        if len(g9):
            L.append(r"\multicolumn{3}{@{}p{5.4in}}{\textbf{R9} bundled over free price, same rule, OLLB $m{=}39$, $B$ = 20 \emph{(threshold: CI above 1; ratio differs by rule)}}\\")
            RN = {"zmean": "z-mean", "copeland": "Copeland", "borda": "Borda", "median": "median", "min": "min", "plurality": "plurality"}
            rr = g9[g9.rule.isin(RN)]
            mm = g9[g9.rule.isin(["mean", "meanh"])]
            if len(mm):
                L.append(ROW("mean, flat and hierarchical", f"{mm.value.mean():.2f} [{mm.ci_lo.min():.2f}, {mm.ci_hi.max():.2f}]", tex("/".join(sorted(set(mm.verdict))))))
            f9 = lambda r: f"{RN[r.rule]} {r.value:.1f} [{r.ci_lo:.1f}, {r.ci_hi:.1f}]" if r.value >= 10 else f"{RN[r.rule]} {r.value:.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}]"
            for verdict, h in rr.groupby("verdict", sort=False):
                for i in range(0, len(h), 2):
                    c = h.iloc[i:i + 2]
                    L.append(ROW("rules with the bundle dearer" if i == 0 and False else "", "; ".join(f9(r) for _, r in c.iterrows()), tex(verdict)))
            for _, r in g9[g9.rule == "differs by rule"].iterrows():
                L.append(ROW("spread across rules", f"largest over smallest ratio {r.value:.1f}", tex(r.verdict)))
    L += [r"\bottomrule", r"\multicolumn{3}{@{}p{5.4in}}{\textsuperscript{a}\,The cross-board $R^2$ is dominated by the scale mismatch between boards; the within-board rows carry the reading. \emph{failed}: the gap alone is sufficient; \emph{supported}: it is not, and dispersion and correlation add; \emph{partial}: it is not, and they do not add. The OLLB $m{=}6$ board in R1 and R5 is the raw \texttt{results} snapshot. "
          r"Under the cap an infeasible plan counts as infinite cost, so the R5 ``cheaper'' rows there partly reflect feasibility.}\\",
          r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(L), out, "table3_verdicts", [p])

    v = v.copy()
    v["ci"] = v.apply(ci_txt, axis=1)
    L = [r"{\footnotesize", r"\begin{longtable}{@{}lp{0.75in}p{0.9in}p{1.7in}rp{0.75in}l@{}}", r"\toprule",
         r" & Board & Rule(s) & Statistic & Value & 95\% CI & Verdict\\", r"\midrule", r"\endhead"]
    for _, r in v.iterrows():
        L.append(" & ".join(tex(x) for x in (r.R, r.board, r.rule, r.statistic, fmt(r.value), r.ci, r.verdict)) + r"\\")
    L += [r"\bottomrule", r"\end{longtable}", "}"]
    body = "\n".join(L)
    inputs = [p]
    try:
        u, pu = common.load(res, "units")
        inputs.append(pu)
        ucols = [c for c in ["board", "rule", "unit", "cap", "share_feasible", "median_k_frac", "rank_by_cost", "rank_by_breadth"] if c in u]
        body += "\n\\medskip\n\\begingroup\\footnotesize\n" + tabular(u, ucols, [tex(c) for c in ucols], "l" * len(ucols)).replace("\\footnotesize\n", "") + "\n\\endgroup"
    except FileNotFoundError:
        pass
    common.save_table(body, out, "table3_verdicts_full", inputs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for f in (table2, table_price, table3, table_bundled):
        try:
            f(a.results, a.out)
        except FileNotFoundError as e:
            print("skipped", f.__name__, e)
