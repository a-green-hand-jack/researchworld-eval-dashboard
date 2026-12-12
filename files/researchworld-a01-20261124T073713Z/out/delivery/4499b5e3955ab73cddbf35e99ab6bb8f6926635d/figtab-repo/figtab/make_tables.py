"""Tables 2 and 3 as booktabs fragments (\\footnotesize, >= 8 pt at print size).

usage: make_tables.py --results DIR --out DIR

Table 2 (`boards`): the boards, snapshot, m, N, noise source, target set.
Table 3 (`verdicts`): one row per test and board, entries with the verdict word of the file; `table3_full_verdicts` lists every row; `table4_units` ranks rules by unit.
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

ESC = {"_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#", "^": r"\^{}", "{": r"\{", "}": r"\}"}


def tex(x):
    if isinstance(x, float):
        return "--" if np.isnan(x) else f"{x:.3g}"
    s = "".join(ESC.get(c, c) for c in str(x))
    s = re.sub(r"`([^`]*)`", r"\\texttt{\1}", s)
    return (s.replace("->", r"$\to$").replace(">=", r"$\ge$").replace("<=", r"$\le$")
             .replace(">", r"$>$").replace("<", r"$<$").replace(r"R\^{}2", r"$R^2$"))


def tabular(df, cols, heads, align):
    lines = [r"\begin{center}", r"\footnotesize", r"\begin{tabular}{@{}" + align + r"@{}}", r"\toprule",
             " & ".join(heads) + r"\\", r"\midrule"]
    for _, r in df.iterrows():
        lines.append(" & ".join(tex(r[c]) for c in cols) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    return "\n".join(lines)


def shorten(x):
    """Display only: 40-hex commits to 8 characters, repo-internal file paths dropped (both stay in boards.csv)."""
    x = re.sub(r"\b([0-9a-f]{8})[0-9a-f]{32}\b", r"\1", str(x))
    x = re.sub(r"\s*\((?:manifest[^)]*|)?(?:data_proc|data_meta)/[^)]*\)", "", x)
    return x


def table2(res, out):
    b, p = common.load(res, "boards")
    b = b.copy()
    for c in ("snapshot", "noise_source"):
        b[c] = b[c].map(shorten)
    cols = [c for c in ["board", "m", "N", "n_targets", "snapshot", "noise_source"] if c in b]
    heads = {"board": "Board", "snapshot": "Snapshot", "m": "$m$", "N": "$N$", "noise_source": "Noise", "n_targets": "Targets"}
    align = {"board": "l", "m": "r", "N": "r", "n_targets": "r",
             "snapshot": r">{\raggedright\arraybackslash}p{2.2in}",
             "noise_source": r">{\raggedright\arraybackslash}p{1.2in}"}
    common.save_table(tabular(b, cols, [heads[c] for c in cols], "".join(align[c] for c in cols)),
                      out, "table2_boards", [p])


def num(x):
    return f"{x:.2g}" if abs(x) < 100 else f"{x:.0f}"


def entry(r, label=None):
    """One result as text: label value [CI] verdict; the verdict word is the file's."""
    t = f"{tex(label or r['rule'])}: {num(r['value'])}"
    if pd.notna(r.get("ci_lo")) and pd.notna(r.get("ci_hi")):
        t += f" [{num(r['ci_lo'])}, {num(r['ci_hi'])}]"
    return t + f", \\emph{{{tex(r['verdict'])}}}"


RAW = r">{\raggedright\arraybackslash}"
MARK = {"supported": r"$\checkmark$", "partial": r"($\checkmark$)", "failed": r"$\times$"}
COND = {  # one clause per test: where it was tested (descriptive; the numbers are the file's)
    "R1": "entries: $\\Delta k/m$ of the rule minus the mean family (official mean on OLLB $m{=}39$) [CI], share of targets needing more; $b$ = median $B^*$ of the mean family (in $\\sigma$), own incumbent, top-30 targets",
    "R2": "largest share over $B\\in\\{2,\\dots,100\\}$ points and both incumbent modes, top-30 targets",
    "R3": "leave-one-family-out CV, log price on log gap, ceilings only, own incumbent; worst of the three boards",
    "R3-transfer": "worst of six directions (fit on one board, test on another)",
    "R4": "primary $b=2\\sigma$ (row), $b=1,4\\sigma$ below it",
    "R5": "rules ordered by median price in four cost units (points, $\\sigma$, headroom, convex), capped and uncapped",
}


def sg(x, d=2):
    """Signed-number text with a TeX minus."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    s = f"{x:.{3 if abs(x) < 0.1 and x != 0 else d}f}" if abs(x) < 100 else f"{x:.0f}"
    return s.replace("-", "$-$")


def ci_txt(r, d=2):
    if pd.notna(r.get("ci_lo")) and pd.notna(r.get("ci_hi")):
        return f" [{sg(r['ci_lo'], d)}, {sg(r['ci_hi'], d)}]"
    return ""


def table3(res, out):
    """Main-text Table 3: a header row per test (claim, rule, condition from the file), one row per board; marks = the file's verdict."""
    v, p = common.load(res, "verdicts")
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}" + RAW + "p{0.9in}" + RAW + r"p{4.35in}@{}}", r"\toprule"]
    first = True
    BN = {"helm_mmlu": "HELM $m{=}57$", "ollb_bench": "OLLB $m{=}6$", "ollb_bench_raw": "OLLB $m{=}6$, raw", "ollb_sub": "OLLB $m{=}39$"}
    for R in ["R1", "R2", "R3", "R3-transfer", "R4", "R5"]:
        g = v[v.R == R]
        head = (f"\\textbf{{{tex(R)}}}\; {tex(g.claim.iloc[0])}. \\emph{{Rule:}} {tex(g.threshold.iloc[0])}. "
                f"\\emph{{Tested:}} {COND[R]}.")
        lines += ([] if first else [r"\midrule"]) + [r"\multicolumn{2}{@{}" + RAW + r"p{5.3in}@{}}{" + head + r"}\\"]
        first = False
        if R == "R1":
            for board, gb in g.groupby("board", sort=False):
                e = [f"{tex(r['rule'].split(' vs ')[0])} {sg(r['diff_mean'])}{ci_txt(r)}, share {r['value']:.2f} {MARK[r['verdict']]}"
                     for _, r in gb.iterrows()]
                lines.append(f"{BN.get(board, tex(board))} & " + "; ".join(e) + r"\\")
        elif R == "R2":
            for board, gb in g.groupby("board", sort=False):
                r = gb.assign(own=gb.statistic.str.contains("own")).sort_values(["value", "own"], ascending=False).iloc[0]
                m = re.search(r"\((\w+), B=([\d.]+) points\)", r["statistic"])
                lines.append(f"{BN.get(board, tex(board))} & largest share of targets for which one rule is cheapest: "
                             f"{tex(r['rule'].replace('lowest-depth rule: ', ''))} {r['value']:.2f} ({m.group(1)}, $B={m.group(2).rstrip('0').rstrip('.')}$) {MARK[r['verdict']]}\\\\")
        elif R == "R3":
            e = []
            for _, r in g.iterrows():
                m = re.search(r"R\^2 by board \(gap -> gap\+disp\+corr\): (.*)$", r["detail"])
                per = {x.split()[0]: x.split()[1] for x in m.group(1).split("; ")}
                worst = min(per, key=lambda k: float(per[k].split("->")[0]))  # board with the lowest gap-only R^2
                e.append(f"{tex(r['rule'])} {sg(r['value'])}{ci_txt(r)}$\\to${sg(float(per[worst].split('->')[1]))} {MARK[r['verdict']]}")
            lines.append(r"3 boards & Worst board, $R^2$ of gap only [CI] $\to$ gap + dispersion + correlation:\newline " + r";\newline ".join("; ".join(e[i:i + 2]) for i in range(0, len(e), 2)) + r"\\")
        elif R == "R3-transfer":
            lo, hi = g.loc[g.value.idxmin()], g.loc[g.value.idxmax()]
            vs = ", ".join(sorted({MARK[x] for x in g.verdict}))
            lines.append(f"6 board pairs & Held-out $R^2$ of gap only, 7 rules: from {sg(lo['value'], 0)} ({tex(lo['rule'])}) "
                         f"to {sg(hi['value'])} ({tex(hi['rule'])}); CI lower bound below 0.9 for all; verdict {vs} for all (not a test of sufficiency)\\\\")
        elif R == "R4":
            for _, r in g.iterrows():
                ds = {float(a): (float(b), float(c), float(d_)) for a, b, c, d_ in re.findall(r"(\d+):(-?[\d.]+) \[(-?[\d.]+),(-?[\d.]+)\]", r["detail"])}
                nm = "slope per $\\ln m$" if "slope" in r["statistic"] else "change $6\\to39$"
                oth = "; ".join(f"{int(b)}$\\sigma$ {sg(x[0])} [{sg(x[1])}, {sg(x[2])}]" for b, x in ds.items() if b != 2)
                lines.append(f"{'HELM subsets' if 'helm' in r['board'] else 'OLLB'} & {nm}: {sg(r['value'])}{ci_txt(r)} {MARK[r['verdict']]} at $2\\sigma$; {oth}\\\\")
        elif R == "R5":
            import ast
            for board, gb in g.groupby("board", sort=False):
                e = []
                for _, r in gb.iterrows():
                    cap = "uncapped" if "(inf)" in r["rule"] else "capped"
                    dirs = ast.literal_eval(r["detail"].split(": ", 1)[1])
                    k = sum(dirs.values())
                    e.append(f"{cap}: min $\\tau$ {r['value']:.2f}, median-type cheaper in {k} of {len(dirs)} units {MARK[r['verdict']]}")
                lines.append(f"{BN.get(board, tex(board))} & " + "; ".join(e) + r"\\")
    lines += [r"\bottomrule", r"\multicolumn{2}{@{}p{5.3in}@{}}{\footnotesize $\checkmark$: the claim above is supported; ($\checkmark$): partly; $\times$: not supported. "
              r"Brackets: 95\% cluster bootstrap by target family (and incumbent where the file says so).}\\",
              r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "table3_verdicts", [p])


def table3_full(res, out):
    """Appendix: every row of verdicts.csv (longtable)."""
    v, p = common.load(res, "verdicts")
    v = v.copy(); v["ci"] = v.apply(ci, axis=1); v["d"] = v["diff_mean"].map(lambda x: sg(x))
    v["verdict"] = v["verdict"].map(lambda x: x)
    cols = ["R", "board", "rule", "statistic", "value", "d", "ci", "verdict"]
    heads = ["Test", "Board", "Rule", "Statistic", "Value", "Diff.", "95\\% CI", "Verdict"]
    al = "l" + RAW + "p{0.65in}" + RAW + "p{0.65in}" + RAW + "p{1.2in}rr" + RAW + "p{0.9in}l"
    BN = {"helm_mmlu": "HELM $m{=}57$", "ollb_bench": "OLLB $m{=}6$", "ollb_bench_raw": "OLLB $m{=}6$ raw", "ollb_sub": "OLLB $m{=}39$",
          "helm_mmlu; ollb_bench; ollb_sub": "3 boards"}
    lines = [r"{\footnotesize", r"\setlength{\tabcolsep}{2pt}", r"\begin{longtable}{@{}" + al + "@{}}", r"\toprule", " & ".join(heads) + r"\\", r"\midrule", r"\endhead"]
    for _, r in v.iterrows():
        cells = [tex(r[c]) if c not in ("d", "ci") else str(r[c]) for c in cols]
        cells[1] = BN.get(r["board"], "6 board pairs" if "->" in r["board"] else tex(r["board"]))
        cells[4] = sg(r["value"])
        lines.append(" & ".join(cells) + r"\\")
    lines += [r"\bottomrule", r"\end{longtable}}"]
    common.save_table("\n".join(lines), out, "table3_full_verdicts", [p])


def tableA1(res, out):
    """Appendix: the exact solver against four simple developers at B = 10 points (E5)."""
    e, p = common.load(res, "e5_summary")
    e = e[(e.B == 10.0) & (e.developer != "exact")]
    devs = ["uniform", "greedy", "random", "hardest"]
    boards = [("helm", "HELM MMLU"), ("m39", "OLLB sub-tasks")]
    rules = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3.5pt}",
             r"\begin{tabular}{@{}l" + "rrrr" * len(boards) + r"@{}}", r"\toprule",
             " & " + " & ".join(f"\\multicolumn{{4}}{{c}}{{{b}}}" for _, b in boards) + r"\\",
             r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}", "rule & " + " & ".join(d for _ in boards for d in devs) + r"\\", r"\midrule"]
    for r in rules:
        cells = []
        for b, _ in boards:
            for d in devs:
                q = e[(e.board == b) & (e.rule == r) & (e.developer == d)]
                cells.append("--" if q.empty else f"{q.median_depth_ratio.iloc[0]:.2f}" if q.median_depth_ratio.iloc[0] < 10 else f"{q.median_depth_ratio.iloc[0]:.0f}")
        lines.append(tex(r) + " & " + " & ".join(cells) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "tableA1_developers", [p])


def tableA2(res, out):
    """Appendix: solver check against brute force, then re-verification and optimality gaps on the real boards."""
    s, p = common.load(res, "solver_check")
    bf = s[~s.instance_class.str.startswith("real-board")]
    rb = s[s.instance_class.str.startswith("real-board")].copy()
    rb["board"] = rb.instance_class.str.extract(r"board (\w+)$")[0]
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}l" + RAW + "p{3.5in}rrl@{}}", r"\toprule",
             r"rule & instance class & $n$ & agree & largest\\", r"\midrule"]
    for _, r in bf.iterrows():
        lines.append(f"{tex(r['rule'])} & {tex(r['instance_class'])} & {int(r['n_instances'])} & {int(r['n_agree'])} & {tex(r['max_size'])}\\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\vspace{6pt}", "",
              r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
              r"rule & HELM MMLU & OLLB $m{=}6$ & OLLB $m{=}39$\\", r"\midrule"]
    for r_ in rb.rule.unique():
        cells = []
        for b in ["helm_mmlu", "ollb_bench", "ollb_sub"]:
            q = rb[(rb.rule == r_) & (rb.board == b)].iloc[0]
            g = 0.0 if pd.isna(q.max_opt_gap) else q.max_opt_gap
            k = int(0 if pd.isna(q.n_opt_gap_gt_1e_4) else q.n_opt_gap_gt_1e_4)
            cells.append(f"{g:.2g} ({k}/{int(q.n_instances)})" if g > 0 else f"0 (0/{int(q.n_instances)})")
        lines.append(tex(r_) + " & " + " & ".join(cells) + r"\\")
    ok = bool((rb.n_agree == rb.n_instances).all())
    lines += [r"\bottomrule",
              r"\multicolumn{4}{@{}p{4in}@{}}{Real boards: largest relative MIP gap over the plans solved as MIP (plans with gap $>10^{-4}$ / plans); "
              + ("every plan was re-checked with the rule and is first." if ok else "see file.") + r"}\\",
              r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "tableA2_solver", [p])


def table_price(res, out):
    """Main text: what first place costs, in points, per rule and board (top-30 targets, own incumbent, ceilings)."""
    p = os.path.join(res, "headline.json")
    h = json.load(open(p))
    d = pd.DataFrame(h["price_top30_own_ceilings"])
    boards = [("helm_mmlu", "HELM MMLU ($m{=}57$)"), ("ollb_bench", "OLLB ($m{=}6$)"), ("ollb_sub", "OLLB sub-tasks ($m{=}39$)")]
    rules = [r for r in ["mean", "meanh", "zmean", "median", "min", "borda", "plurality", "copeland"] if r in set(d.rule)]
    label = {"meanh": "mean, official weighted"}
    feas = bool((d.share_feasible == 1).all())
    cols = ["pts", "$k/m$", "targ."] if feas else ["pts", "feas.", "$k/m$", "targ."]
    nc = len(cols)

    def pts(x):
        return f"{x:.0f}" if x >= 100 else f"{x:.2g}"

    def mult(x):
        return f"{x:.0f}" if x >= 10 else f"{x:.1f}"

    best = {b: d[(d.board == b) & (d.rule != "meanh")].set_index("rule").median_depth_points.idxmin() for b, _ in boards}
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
             r"\begin{tabular}{@{}l" + ("r" * nc) * len(boards) + r"@{}}", r"\toprule",
             " & " + " & ".join(f"\\multicolumn{{{nc}}}{{c}}{{{b}}}" for _, b in boards) + r"\\",
             " ".join(f"\\cmidrule(lr){{{2 + i * nc}-{1 + (i + 1) * nc}}}" for i in range(len(boards))),
             "rule & " + " & ".join(" & ".join(cols) for _ in boards) + r"\\", r"\midrule"]
    for r in rules:
        cells = []
        for b, _ in boards:
            q = d[(d.board == b) & (d.rule == r)]
            if q.empty:
                cells += ["--"] * nc
                continue
            q = q.iloc[0]
            c = pts(q.median_depth_points)
            if best[b] == r:
                c = f"\\textbf{{{c}}}"
            row = [c] + ([] if feas else [f"{q.share_feasible:.2f}"]) + [f"{q.median_breadth_frac:.2f}", mult(q.median_targeting_mult)]
            cells += row
        lines.append(tex(label.get(r, r)) + " & " + " & ".join(cells) + r"\\")
    nmin = int(d.n_in_medians.min()); n = int(d.n_targets.max())
    fe = f"All {n} targets are feasible for every rule. " if feas else ""
    note = (f"pts: median total boost in points at ceilings ($B{{=}}100$) over the top-{n} targets by the official rule, own incumbent; "
            f"targets already first under the rule (price 0) are left out of the medians (at most {n - nmin} of {n}). "
            f"$k/m$: median breadth fraction. targ.: median targeting multiplier = best uniform plan / optimum (flat mean = 1 by construction). "
            f"{fe}Bold: cheapest rule. On OLLB sub-tasks \\texttt{{mean}} is the flat mean over the 39 tasks.")
    lines += [r"\bottomrule", r"\end{tabular}", r"\par\smallskip", f"\\parbox{{5.3in}}{{\\footnotesize {note}}}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "table_price", [p])


def table_units(res, out):
    """Appendix: rank of each rule by median cost (1 = cheapest) in each unit, uncapped."""
    u, p = common.load(res, "units")
    u = u[u.cap == "inf"]
    units = ["points", "sigma", "headroom", "convex2"]
    boards = [b for b in ["helm_mmlu", "ollb_bench_raw", "ollb_sub"] if b in set(u.board)]
    rules = [r for r in ["mean", "zmean", "meanh", "median", "min", "borda", "plurality", "copeland"] if r in set(u.rule)]
    lines = [r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}l" + "cccc" * len(boards) + r"@{}}", r"\toprule",
             " & " + " & ".join(f"\\multicolumn{{4}}{{c}}{{{tex(b)}}}" for b in boards) + r"\\",
             r" \cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(lr){10-13}",
             "rule & " + " & ".join(tex(x) for _ in boards for x in units) + r"\\", r"\midrule"]
    for r in rules:
        cells = []
        for b in boards:
            for x in units:
                q = u[(u.board == b) & (u.rule == r) & (u.unit == x)]
                cells.append("--" if q.empty or pd.isna(q.rank_by_cost.iloc[0]) else str(int(q.rank_by_cost.iloc[0])))
        lines.append(tex(r) + " & " + " & ".join(cells) + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}"]
    common.save_table("\n".join(lines), out, "table4_units", [p])


def ci(r):
    if pd.notna(r.get("ci_lo")) and pd.notna(r.get("ci_hi")):
        return f"[{r.ci_lo:.3g}, {r.ci_hi:.3g}]"
    return "--"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for f in (table_price, table2, table3, table3_full, tableA1, tableA2, table_units):
        try:
            f(a.results, a.out)
        except FileNotFoundError as e:
            print("skipped", f.__name__, e)
