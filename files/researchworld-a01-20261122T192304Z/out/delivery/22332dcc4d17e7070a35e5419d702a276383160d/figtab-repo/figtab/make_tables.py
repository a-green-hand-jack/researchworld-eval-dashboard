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

ESC = {"{": r"\{", "}": r"\}", "_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#"}


def tex(x):
    if isinstance(x, float):
        return "--" if np.isnan(x) else f"{x:.3g}"
    s = str(x).replace("R^2", "R2SQ")
    s = "".join(ESC.get(c, c) for c in s)
    s = s.replace(">=", r"$\ge$").replace("<=", r"$\le$").replace("R2SQ", "$R^2$")
    return s.replace(">0", "$>0$").replace(" > ", " $>$ ").replace("<", "$<$")


def tabular(df, cols, heads, align):
    lines = [r"\begin{center}", r"\footnotesize", r"\begin{tabular}{@{}" + align + r"@{}}", r"\toprule",
             " & ".join(heads) + r"\\", r"\midrule"]
    for _, r in df.iterrows():
        lines.append(" & ".join(tex(r[c]) for c in cols) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    return "\n".join(lines)


def short(x, stop=" ("):
    """Clause before the first parenthesis/semicolon; the full text stays in boards.csv."""
    x = str(x).replace("`", "")
    for s in (stop, ";", ","):
        x = x.split(s)[0]
    return x


def table2(res, out):
    b, p = common.load(res, "boards")
    b = b.copy()
    names = {"helm_mmlu": "HELM MMLU", "ollb_bench": "OLLB benchmark level (\\texttt{contents})", "ollb_bench_raw": "OLLB benchmark level (\\texttt{results})", "ollb_sub": "OLLB sub-task level (\\texttt{results})"}
    b["board"] = b["board"].map(names)
    b["snapshot"] = b["snapshot"].map(short)
    b["noise_source"] = b["noise_source"].map(short)
    b["snapshot"] = [("release v1.13.0, " if "HELM" in sn else "snapshot of ") + str(d) for sn, d in zip(b["snapshot"], b["date"])]
    cols = ["board", "snapshot", "m", "N", "n_targets", "noise_source"]
    heads = ["Board", "Snapshot", "$m$", "$N$", "Targets", "Noise"]
    RA = r">{\raggedright\arraybackslash}"; align = RA + r"p{3.7cm}" + RA + r"p{2.9cm}rrr" + RA + r"p{3.3cm}"   # sums to under the 5.5 in text width
    lines = [r"\begin{center}", r"\footnotesize", r"\begin{tabular}{@{}" + align + r"@{}}", r"\toprule", " & ".join(heads) + r"\\", r"\midrule"]
    for _, r in b.iterrows():
        row = [r.board.replace("\\\\texttt", "\\texttt")] + [tex(r[c]) for c in cols[1:]]
        lines.append(" & ".join(row) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "table2_boards", [p])


def num(x):
    return f"{x:.3g}".replace("-", "$-$")


def ci(r):
    if pd.notna(r.get("ci_lo")) and pd.notna(r.get("ci_hi")):
        return f"[{num(r.ci_lo)}, {num(r.ci_hi)}]"
    return "--"


BOARD = {"helm_mmlu (random subsets)": "HELM subsets", "ollb (m=39 free vs m=6 bundled)": r"OLLB $6\to39$",
         "helm_mmlu": "HELM MMLU", "ollb_bench": "OLLB $m{=}6$ (c)", "ollb_bench_raw": "OLLB $m{=}6$ (r)", "ollb_sub": "OLLB $m{=}39$"}
PAPER_BOARD = {"helm_mmlu": "HELM MMLU", "ollb_bench": "OLLB benchmark level (\\texttt{contents})",
               "ollb_bench_raw": "OLLB benchmark level (\\texttt{results})", "ollb_sub": "OLLB sub-task level"}
RULE_TEX = {"mean": "mean", "meanh": "mean (hier.)", "zmean": "z-mean", "median": "median", "min": "min", "borda": "Borda",
            "plurality": "plurality", "copeland": "Copeland"}
LETTER = {"supported": "S", "partial": "P", "failed": "F"}
ARROW = {"more breadth": "$\\uparrow$", "less breadth": "$\\downarrow$", "no difference": "="}
PRE_C, POST_C = [1.0, 1.5, 2.0], [3.0, 5.0, 8.0, 100.0]
HDR = r"\setlength{\tabcolsep}{3pt}"


def sgn(x, nd=2):
    t = f"{x:+.{nd}f}"
    if float(t) == 0:
        t = f"{0:.{nd}f}"
    return t.replace("-", "$-$")


def cell_ci(r, nd=2):
    return f"{sgn(r.mean_diff_kfrac, nd)} [{sgn(r.ci_lo, nd)}, {sgn(r.ci_hi, nd)}]"


def r1_grid(res):
    """Per board and rule, the share of targets needing more breadth at each c with its verdict letter and direction (pre-specified and post hoc c)."""
    v, pv = common.load(res, "verdicts")
    d, pd_ = common.load(res, "r1_detail")
    v1 = v[v.R == "R1"]
    cs = PRE_C + POST_C
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "r" * 3 + "l" + "r" * 4 + "}", r"\toprule",
             r" & \multicolumn{4}{c}{pre-specified $c$} & \multicolumn{4}{c}{post hoc $c$}\\",
             r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
             "R1: board, rule & " + " & ".join(f"{c:g}" for c in PRE_C) + " & verdict & " + " & ".join(f"{c:g}" for c in POST_C) + r"\\", r"\midrule"]
    last = None
    for _, r in v1.iterrows():
        rule, ref = [x.strip() for x in r.rule.split(" vs ")]
        board = BOARD[r.board]
        if board != last:
            if last is not None:
                lines.append(r"\addlinespace[2pt]")
            last = board
        row = [f"{board.replace(' (results)', ' (r)').replace(' (contents)', ' (c)')}, {RULE_TEX[rule]}"]
        g = d[(d.board == r.board) & (d.rule == rule) & (d.reference == ref) & d.infeasible_counted_as_1]
        for c in cs:
            q = g[np.isclose(g.c, c)]
            assert len(q) == 1, (r.board, rule, c, len(q))
            q = q.iloc[0]
            row.append(f"{q.share_more_breadth:.2f}\\,{LETTER[q.verdict]}{ARROW[q.direction]}")
            if c == 2.0:
                row.append(tex(r.verdict))
        lines.append(" & ".join(row) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    return "\n".join(lines), [pv, pd_]


def r1_main(res):
    """R1 block of the full verdict table: per board and rule, the share of targets and the paired breadth difference
    [95% CI] at the weakest pre-specified c (the c whose share is the file's value), then the file's verdict."""
    v, pv = common.load(res, "verdicts")
    d, pd_ = common.load(res, "r1_detail")
    d = d[d.infeasible_counted_as_1]
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrl}", r"\toprule",
             r"R1: board, rule & weakest $c$ & share of targets & paired difference in $k/m$ [95\% CI] & verdict\\", r"\midrule"]
    last = None
    for _, r in v[v.R == "R1"].iterrows():
        rule, ref = [x.strip() for x in r.rule.split(" vs ")]
        board = BOARD[r.board]
        if board != last:
            if last is not None:
                lines.append(r"\addlinespace[2pt]")
            last = board
        g = d[(d.board == r.board) & (d.rule == rule) & (d.reference == ref) & d.c.isin(PRE_C) & np.isclose(d.share_more_breadth, r.value)]
        g = g[g.verdict == r.verdict]
        assert len(g) >= 1, (r.board, rule)
        q = g.iloc[0]          # ties between c values have the same verdict and the same share
        assert np.isclose(q.ci_lo, r.ci_lo) and np.isclose(q.ci_hi, r.ci_hi), (r.board, rule, q.c)
        lines.append(" & ".join([f"{board}, {RULE_TEX[rule]}", f"{q.c:g}", f"{r.value:.2f}", cell_ci(q), tex(r.verdict)]) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    return "\n".join(lines), [pv, pd_]


def r1_grid_table(res, out):
    t, ins = r1_grid(res)
    note = (r"{\footnotesize Share of targets needing a larger breadth fraction than the mean family at each $c$; "
            r"S supported, P partial, F failed at that $c$; $\uparrow$ / $\downarrow$ / $=$: the paired difference in $k/m$ is above / below / not different from 0 (CIs in the R1 detail table). "
            r"$c\ge3$ were added after the first results and are not pre-specified; the verdict is the weakest over $c\in\{1,1.5,2\}$.}")
    body = "\n".join([r"\begin{center}", r"\footnotesize", HDR, t, r"\end{center}", note])
    common.save_table(body, out, "tableA_r1_grid", ins)


def r3n(x):
    """R^2 values run to -10^3 for the price: two decimals below 10 in size, one below 100, none above."""
    t = f"{x:.2f}" if abs(x) < 10 else (f"{x:.1f}" if abs(x) < 100 else f"{x:.0f}")
    return t.replace("-", "$-$")


R3_GROUPS = (("tested on another", "as specified"), ("re-estimated", "intercept re-estimated (post hoc)"), ("within board", "within board"))


def r3_rows(v):
    """R3 rows of verdicts.csv by group (cross-board as specified, intercept re-estimated post hoc, within board), one row per rule."""
    out = {}
    for key, _ in R3_GROUPS:
        g = v[(v.R == "R3") & v.board.str.contains(key)]
        assert len(g) == len(RULE_ORDER) and set(g.rule) == set(RULE_ORDER), key
        out[key] = g.set_index("rule")
    return out


def r25_block(res):
    v, p = common.load(res, "verdicts")
    rc, prc = common.load(res, "r2_ci")
    short_b = {"helm_mmlu": "HELM", "ollb_bench": "OLLB 6 (c)", "ollb_bench_raw": "OLLB 6 (r)", "ollb_sub": "OLLB 39"}
    tab = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llllr}", r"\toprule"]
    lines = tab + [r" & Board & Statistic & Value [95\% CI] & Verdict\\", r"\midrule"]
    for k, (_, r) in enumerate(v[v.R == "R2"].iterrows()):
        rule = str(r.rule).split(": ")[1]
        lines.append(" & ".join(["R2" if k == 0 else "", short_b[r.board] + (", top 30" if r.board == "helm_mmlu" else ""), "largest share, one rule cheapest",
                                 f"{r.value:.2f} ({RULE_TEX[rule]}) [{r.ci_lo:.2f}, {r.ci_hi:.2f}]", tex(r.verdict)]) + r"\\")
        if r.board == "helm_mmlu":
            q = rc[(rc.board == "helm_mmlu") & (rc.targets == "all")].iloc[0]
            lines.append(" & ".join(["", "HELM, all 79", "largest share, one rule cheapest",
                                     f"{q.top_share:.2f} ({RULE_TEX[q.top_rule]}) [{q.max_lo:.2f}, {q.max_hi:.2f}]", "--"]) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    r2 = "\n".join(lines)
    g3 = r3_rows(v)
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lllll}", r"\toprule",
             r" & Rule & as specified & intercept re-estimated (post hoc) [95\% CI] & within board\\", r"\midrule"]
    for k, rule in enumerate(RULE_ORDER):
        c = [g3[key].loc[rule] for key, _ in R3_GROUPS]
        lines.append(" & ".join(["R3" if k == 0 else "", RULE_TEX[rule], f"{r3n(c[0].value)}\\,{LETTER[c[0].verdict]}",
                                 f"{r3n(c[1].value)} [{r3n(c[1].ci_lo)}, {r3n(c[1].ci_hi)}]\\,{LETTER[c[1].verdict]}", f"{r3n(c[2].value)}\\,{LETTER[c[2].verdict]}"]) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    r3 = "\n".join(lines)
    lines = tab + [r" & Board & Statistic & Value [95\% CI] & Verdict\\", r"\midrule"]
    for k, (_, r) in enumerate(v[v.R == "R4"].iterrows()):
        lab = "slope per $\\ln m$ ($b{=}2\\sigma$)" if k == 0 else "change $6\\to39$ ($b{=}2\\sigma$)"
        lines.append(" & ".join(["R4" if k == 0 else "", "HELM subsets" if k == 0 else "OLLB", lab, f"{sgn(r.value, 3)} [{sgn(r.ci_lo, 3)}, {sgn(r.ci_hi, 3)}]", tex(r.verdict)]) + r"\\")
    lines.append(r"\addlinespace[2pt]")
    w = v[v.R == "R5"]
    for k, bd in enumerate(dict.fromkeys(w.board)):
        c = w[(w.board == bd) & w.rule.str.contains(r"\(cap\)")].iloc[0]
        i = w[(w.board == bd) & w.rule.str.contains(r"\(inf\)")].iloc[0]
        lines.append(" & ".join(["R5" if k == 0 else "", short_b[bd], "min $\\tau$, cap / no cap", f"{c.value:.2f} / {i.value:.2f}", f"{tex(c.verdict)} / {tex(i.verdict)}"]) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    return "\n\\medskip\n".join([r2, r3, "\n".join(lines)]), [p, prc]


def table3(res, out):
    """Main-text Table 3: verdict matrix, one row per test and rule, one column per board, cells = the file's verdict word."""
    v, p = common.load(res, "verdicts")
    cols = [("helm_mmlu", "ollb_bench_raw", "ollb_sub"), ("helm_mmlu", "ollb_bench", "ollb_sub")]   # R1/R5 use ollb_bench_raw, R2 ollb_bench

    def cell(sel):
        assert len(sel) <= 1
        return tex(sel.iloc[0].verdict) if len(sel) else "--"

    rows = []
    for rule in ("median", "plurality", "copeland"):
        ref = lambda b: "meanh" if b == "ollb_sub" else "mean"
        rows.append((f"R1 {RULE_TEX[rule]}", [cell(v[(v.R == "R1") & (v.board == b) & (v.rule == f"{rule} vs {ref(b)}")]) for b in cols[0]]))
    rows.append(("R2", [cell(v[(v.R == "R2") & (v.board == b)]) for b in cols[1]]))
    r4 = v[v.R == "R4"]
    rows.append(("R4", [cell(r4[r4.board.str.startswith("helm")]), "--", cell(r4[r4.board.str.startswith("ollb")])]))
    for tag in ("cap", "inf"):
        rows.append((f"R5 ({tag})", [cell(v[(v.R == "R5") & (v.board == b) & v.rule.str.contains(rf"\({tag}\)")]) for b in cols[0]]))
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{6pt}\renewcommand{\arraystretch}{0.95}",
             r"\begin{tabular}{@{}lccc@{}}", r"\toprule", r"Test and rule & HELM MMLU & OLLB $m{=}6$ & OLLB $m{=}39$\\", r"\midrule"]
    for k, (lab, cs) in enumerate(rows):
        if k in (3, 4, 5):
            lines.append(r"\addlinespace[1pt]")
        lines.append(" & ".join([lab] + cs) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "table3_verdicts", [p])


def table_verdicts_full(res, out):
    """Appendix: every pre-specified verdict with its statistic, CI and threshold (R1 share and paired difference stated separately)."""
    t1, ins1 = r1_main(res)
    t2, ins2 = r25_block(res)
    note = (r"{\footnotesize R1: share of targets for which the rule needs a larger breadth fraction $k/m$ than the mean family at budget $b=c\times$ the mean family's median $B^\ast$, "
            r"and the cluster-bootstrap CI of the paired difference in $k/m$ (rule minus mean family; negative = the rule is cheaper in breadth), both at the weakest pre-specified $c$ "
            r"(all $c$, post hoc ones included, in the R1 tables). Thresholds: share $\ge0.8$ and difference CI above 0 (supported), share $0.6$--$0.8$ and CI above 0 (partial). "
            r"OLLB $m{=}6$: (c) \texttt{contents}, used for R2; (r) \texttt{results}, used for R1 and R5. R2 \emph{supported} means no rule is cheapest for $\ge0.9$ of the targets. "
            r"R3: held-out $R^2$ of log price on the log gap, threshold $0.9$, smallest over the board pairs (cross-board) or boards (within board); S = \emph{supported} (the gap alone is not sufficient), F = \emph{failed} (the gap suffices); the intercept re-estimated on the test board is a post hoc variant, so that only the slope transfers, with the cluster-bootstrap CI of the smallest pair. R2: the CI is the cluster bootstrap over model families of the maximum share, cell selection included; the all-79 row is a sensitivity check on the HELM target set and has no verdict of its own. R4 \emph{supported} needs the CI above 0. "
            r"R5 \emph{supported} means the median-type versus mean-type price comparison has the same direction in every cost unit in which it is defined and the rule orders of the units agree ($\tau\ge0.5$); the direction is undefined in a unit when both groups are infeasible for most targets (HELM, cap, headroom unit).}")
    body = "\n".join([r"\begin{center}", r"\footnotesize", HDR, t1, r"\medskip", t2, r"\end{center}", note])
    common.save_table(body, out, "tableA_verdicts_full", list(dict.fromkeys(ins1 + ins2)))


def tableA_r1(res, out):
    d, p = common.load(res, "r1_detail")
    d = d[d.infeasible_counted_as_1]
    rules = ["median", "plurality", "copeland"]
    cs = PRE_C + POST_C
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrrrrr}", r"\toprule",
             r"$c$ & share & diff [95\% CI] & share & diff [95\% CI] & share & diff [95\% CI]\\"]
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "rl" * 3 + "}", r"\toprule"]
    for bd in ["helm_mmlu", "ollb_bench_raw", "ollb_sub"]:
        g = d[d.board == bd]
        lines.append(r"\midrule")
        lines.append(rf"\multicolumn{{7}}{{l}}{{\textbf{{{BOARD[bd]}}} (reference: {'mean (hier.), z-mean' if bd == 'ollb_sub' else 'mean, z-mean'}; $n={int(g.n_targets.max())}$ targets, {int(g.n_clusters.max())} clusters)}}\\")
        lines.append(r"$c$ & \multicolumn{2}{c}{median} & \multicolumn{2}{c}{plurality} & \multicolumn{2}{c}{Copeland}\\")
        lines.append(r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}")
        for c in cs:
            row = [f"{c:g}" + ("$^\\ast$" if c in POST_C else "")]
            for rl in rules:
                q = g[(g.rule == rl) & np.isclose(g.c, c)]
                assert len(q) == 1
                q = q.iloc[0]
                row += [f"{q.share_more_breadth:.2f}", cell_ci(q)]
            lines.append(" & ".join(row) + r"\\")
    lines += [r"\bottomrule", r"\multicolumn{7}{p{13cm}}{share: share of targets needing more breadth than the mean family; diff: mean paired difference in breadth fraction $k/m$ (rule minus mean family), "
              r"cluster-bootstrap 95\% CI. $^\ast$ post hoc extension, not pre-specified. Infeasible targets count as $k/m=1$.}\\", r"\end{tabular*}"]
    body = "\n".join([r"\begin{center}", r"\footnotesize", HDR] + lines + [r"\end{center}"])
    common.save_table(body, out, "tableA_r1_detail", [p])


def tableA_nsub(res, out):
    """R1 against the number of models N (post hoc control): paired difference [CI] and share, c in {1, 1.5}, OLLB m=6 and m=39."""
    d, p = common.load(res, "nsub_r1")
    rules = ["median", "plurality", "copeland"]
    Ns = ["80", "200", "500", "full"]
    cs = [1.0, 1.5]
    boards = [("ollb_bench_raw", r"OLLB $m{=}6$, reference mean ($n=29$ targets)"),
              ("ollb_sub", r"OLLB $m{=}39$, reference mean (hier.)")]

    def r3n(x):
        t = f"{x:.2f}"
        return "0.00" if float(t) == 0 else t.replace("-", "$-$")

    def cell(q, kind):
        if kind == "share":
            return f"{q.share_more_breadth:.2f}"
        t = f"{r3n(q.mean_diff_kfrac)} [{r3n(q.ci_lo)},{r3n(q.ci_hi)}]"
        return rf"\textbf{{{t}}}" if (q.ci_lo > 0 or q.ci_hi < 0) else t

    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "c" * 4 + "}", r"\toprule",
             r" & \multicolumn{4}{c}{number of models $N$ on the board}\\", r"\cmidrule(l){2-5}",
             "rule, $c$ & " + " & ".join(["80", "200", "500", "full"]) + r"\\"]
    for kind, title in (("diff", r"(a) paired difference in $k/m$ to the mean family [95\% CI]"),
                        ("share", r"(b) share of targets needing more breadth than the mean family")):
        lines += [r"\midrule", rf"\multicolumn{{5}}{{l}}{{\textbf{{{title}}}}}\\"]
        for bd, lab in boards:
            g = d[d.board == bd]
            lines.append(rf"\multicolumn{{5}}{{l}}{{\emph{{{lab}}}}}\\")
            for rl in rules:
                for c in cs:
                    row = [f"{RULE_TEX[rl]}, {c:g}"]
                    for N in Ns:
                        q = g[(g.rule == rl) & np.isclose(g.c, c) & (g.N_label == N)]
                        assert len(q) == 1, (bd, rl, c, N, len(q))
                        row.append(cell(q.iloc[0], kind))
                    lines.append(" & ".join(row) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    body = "\n".join([r"\begin{center}", r"\footnotesize", HDR] + lines + [r"\end{center}"])
    common.save_table(body, out, "tableA_nsub", [p])


def tableA_meffect(res, out):
    f, p = common.load(res, "m_effect_fit")
    f = f[f.variant == "inf1"]
    pairs = [("median-type", "median-type (pooled)"), ("median", "median"), ("plurality", "plurality"), ("copeland", "Copeland")]
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrl}", r"\toprule",
             r"Rule group / mean family & $b$ & HELM slope per $\ln m$ [95\% CI] & OLLB change $6\to39$ [95\% CI]\\", r"\midrule"]
    for k, (key, lab) in enumerate(pairs):
        for j, b in enumerate((1.0, 2.0, 4.0)):
            h = f[(f.regime == "helm_subset") & (f.rule_pair == f"{key} / mean+zmean") & (f.statistic == "slope_ratio_vs_ln_m") & np.isclose(f.B_sigma, b)]
            o = f[(f.regime == "ollb_free_vs_bundled") & (f.rule_pair == f"{key} / meanh+zmean") & (f.statistic == "ratio_m39_minus_m6") & np.isclose(f.B_sigma, b)]
            assert len(h) == 1 and len(o) == 1
            h, o = h.iloc[0], o.iloc[0]
            lines.append(" & ".join([lab if j == 0 else "", f"{b:g}$\\sigma$",
                                     f"{sgn(h.slope, 3)} [{sgn(h.ci_lo, 3)}, {sgn(h.ci_hi, 3)}]", f"{sgn(o.slope, 3)} [{sgn(o.ci_lo, 3)}, {sgn(o.ci_hi, 3)}]"]) + r"\\")
        if k < len(pairs) - 1:
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    common.save_table("\n".join([r"\begin{center}", r"\footnotesize", HDR] + lines + [r"\end{center}"]), out, "tableA_meffect", [p])


def tableA_price(res, out):
    p, pp = common.load(res, "price")
    p = p[(p.unit == "points") & (p.incumbent == "own")]
    h = json.load(open(os.path.join(res, "headline.json")))
    hl = {(r["board"], r["rule"]): r for r in h["price_top30_own_ceilings"]}
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrrr}", r"\toprule",
             r"Board & Rule & feasible at $B{=}10$ (\%) & depth, no cap & $B^\ast$ & targeting\\",
             r" & & & median (points) & median (points) & multiplier (median)\\", r"\midrule"]
    for bi, bd in enumerate(["helm_mmlu", "ollb_bench", "ollb_sub"]):
        for k, rl in enumerate(["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]):
            g = p[(p.board == bd) & (p.rule == rl) & np.isclose(p.B, 10)]
            r = hl[(bd, rl)]
            lines.append(" & ".join([PAPER_BOARD[bd].split(" (")[0] if k == 0 else "", RULE_TEX[rl], f"{100 * g.feasible.mean():.0f}",
                                     f"{r['median_depth_points']:.0f}", f"{r['median_B_star']:.1f}", f"{r['median_targeting_mult']:.1f}"]) + r"\\")
        if bi < 2:
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular*}"]
    common.save_table("\n".join([r"\begin{center}", r"\footnotesize", HDR] + lines + [r"\end{center}"]), out, "tableA_price",
                      [pp, os.path.join(res, "headline.json")])


def table_gap(res, out):
    """Appendix: held-out R^2 of log price on log gap per rule: as specified, intercept re-estimated on the test board (post hoc), within a board."""
    v, p = common.load(res, "verdicts")
    g3 = r3_rows(v)
    lines = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llll}", r"\toprule",
             r"Rule & as specified & intercept re-estimated (post hoc) & within board\\", r"\midrule"]
    for rule in RULE_ORDER:
        cells = []
        for key, _ in R3_GROUPS:
            r = g3[key].loc[rule]
            ci_ = f" [{r3n(r.ci_lo)}, {r3n(r.ci_hi)}]" if pd.notna(r.ci_lo) else ""
            cells.append(f"{r3n(r.value)}{ci_}\\,{LETTER[r.verdict]}")
        lines.append(" & ".join([RULE_TEX[rule]] + cells) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}",
              r"\par\smallskip{\footnotesize Held-out $R^2$ of log price on log gap ($B$ at the ceilings), smallest over the board pairs (as specified; intercept re-estimated) or boards (within board), with the 95\% cluster-bootstrap CI of that smallest pair. "
              r"S = \emph{supported}: the gap alone is not sufficient ($R^2<0.9$); F = \emph{failed}: the gap suffices.}"]
    common.save_table("\n".join([r"\begin{center}", r"\footnotesize", HDR] + lines + [r"\end{center}"]), out, "tableA_gap_predictor", [p])


UNITS = [("points", "points"), ("sigma", "$\\sigma$"), ("headroom", "headroom"), ("convex2", "convex $\\gamma{=}2$")]
RULE_ORDER = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]


def table_units(res, out):
    u, p = common.load(res, "units")
    u = u[u.cap == "cap"]
    lines = []
    for b, g in u.groupby("board", sort=False):
        for k, r in enumerate(RULE_ORDER):
            row = [BOARD[b] if k == 0 else "", r]
            for un, _ in UNITS:
                c = g[(g.rule == r) & (g.unit == un)]
                if c.empty or not np.isfinite(c.iloc[0].median_cost):
                    row.append("--")
                else:
                    row.append(f"{int(c.iloc[0].rank_by_cost)}" + ("$^\\dagger$" if bool(c.iloc[0].approx) else ""))
            lines.append(" & ".join(row) + r"\\")
        lines.append(r"\addlinespace")
    heads = ["Board", "Rule"] + [h for _, h in UNITS]
    body = "\n".join([r"\begin{center}", r"\footnotesize", r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule", " & ".join(heads) + r"\\", r"\midrule"]
                      + lines[:-1] + [r"\bottomrule", r"\multicolumn{6}{p{9cm}}{Rank of the rule by median price over targets (1 = cheapest), per cost unit; "
                      r"`--': more than half of the targets infeasible, median undefined; $^\dagger$ MILP upper bound.}\\", r"\end{tabular}", r"\end{center}"])
    common.save_table(body, out, "tableA_units", [p])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for f in (table2, table3, table_verdicts_full, r1_grid_table, tableA_r1, tableA_nsub, tableA_meffect, tableA_price, table_gap, table_units):
        try:
            f(a.results, a.out)
        except FileNotFoundError as e:
            print("skipped", f.__name__, e)
