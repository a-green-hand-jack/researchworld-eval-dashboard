"""Tables 1-4 as LaTeX fragments (booktabs; \\input into the paper) from the result files.
Table 2: leaderboards.csv; Table 3: heuristics.csv; Table 4: summary.csv. Numbers are copied, never recomputed."""
import os
import re

from figtab import style as S

RULE_ORDER = ["mean", "zmean", "pow0.5", "pow2", "pow3", "pow-1", "geo", "median", "min", "max", "borda", "copeland", "plurality"]
BOARD_SHORT = {"helm_mmlu": "HELM MMLU", "oll": "OLL", "oll_sub": "OLL-sub"}
FIELD = {"all": "all", "nomerge": "no merges", "onefam": "one per family", "dedup": "deduplicated"}
HEUR = {"uniform": "uniform", "weakest": "weakest-first", "strongest": "strongest-first", "greedy": "greedy gain/point",
        "random": "random"}


def esc(s):
    return str(s).replace("_", r"\_").replace("%", r"\%")


def write(out, name, lines, tabcolsep=None):
    """tabcolsep (pt): tighter column gap, set inside a group so it does not leak into the paper."""
    if tabcolsep:
        lines = [r"{\setlength{\tabcolsep}{%gpt}" % tabcolsep] + lines + ["}"]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, name + ".tex"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


def caps_of(cap_rule):
    """Short form of the leaderboards.csv cap_rule string: the uniform u set (HELM) or the quantile set (OLL)."""
    m = re.search(r"\b([uq]) in \{([^}]*)\}", cap_rule)
    if not m:
        return esc(cap_rule)
    sym = {"u": "u", "q": "q"}[m.group(1)]
    return f"${sym}\\in\\{{{m.group(2).replace(' ', '')}\\}}$".replace(",", ",\\,")


def table2(a):
    df, m = S.load(a.results, "leaderboards", ["leaderboard", "field", "n_models", "n_tasks", "n_targets", "cap_rule",
                                               "data_version", "data_sha"], {"leaderboard": S.BOARDS})
    L = [r"\begin{tabular}{@{}llrrrl@{}}", r"\toprule",
         r"Leaderboard & Field & Models & Tasks & Targets & Plausible caps \\", r"\midrule"]
    for _, r in df.iterrows():
        L.append(" & ".join([BOARD_SHORT[r.leaderboard], esc(FIELD.get(r.field, r.field)), f"{r.n_models:,}".replace(",", r"\,"),
                             str(r.n_tasks), str(r.n_targets), caps_of(r.cap_rule)]) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    write(a.out, "tab2_leaderboards", L)


def table3(a):
    df, m = S.load(a.results, "heuristics", ["leaderboard", "rule", "heuristic", "excess_median", "lo", "hi", "n_targets",
                                             "infeasible_frac"], {"leaderboard": S.BOARDS})
    for b, d in df.groupby("leaderboard"):
        rules = [r for r in RULE_ORDER if r in set(d.rule)]
        L = [r"\begin{tabular}{@{}l" + "r" * len(rules) + r"@{}}", r"\toprule",
             r" & \multicolumn{" + str(len(rules)) + r"}{c}{excess cost over the exact optimum (\%), median [95\% CI]} \\",
             r"\cmidrule(l){2-" + str(len(rules) + 1) + "}",
             "Heuristic & " + " & ".join(S.rule_style(r)[0] for r in rules) + r" \\", r"\midrule"]
        for h in [h for h in HEUR if h in set(d.heuristic)]:
            cells = []
            for r in rules:
                x = d[(d.rule == r) & (d.heuristic == h)]
                if x.empty:
                    cells.append("--")
                    continue
                x = x.iloc[0]
                c = S.fmt_ci(100 * x.excess_median, 100 * x.lo, 100 * x.hi, 1)
                cells.append(c + (f" ({100 * x.infeasible_frac:.0f}\\% fail)" if x.infeasible_frac > 0 else ""))
            L.append(HEUR[h] + " & " + " & ".join(cells) + r" \\")
        L += [r"\bottomrule", r"\end{tabular}"]
        write(a.out, f"tab3_heuristics_{b}", L, 4)


def table4(a):
    df, m = S.load(a.results, "summary", ["leaderboard", "rule", "unit", "cfp_median", "lo", "hi", "feasible_frac", "f_lo",
                                          "f_hi", "n_targets", "uplift_pct_median"], {"leaderboard": S.BOARDS})
    L = [r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule",
         r"Leaderboard & Rule & CFP (points) & CFP ($z$-units) & Uplift quantile & Feasible \\", r"\midrule"]
    for b in [b for b in S.BOARDS if b in set(df.leaderboard)]:
        rs = [r for r in RULE_ORDER if r in set(df[df.leaderboard == b].rule)]
        first = rs[0]
        for r in rs:
            d = df[(df.leaderboard == b) & (df.rule == r)]
            pt, z = d[d.unit == "points"], d[d.unit == "z"]
            f = d.iloc[0]
            cp = S.fmt_ci(pt.cfp_median.iloc[0], pt.lo.iloc[0], pt.hi.iloc[0]) if len(pt) else "--"
            cz = S.fmt_ci(z.cfp_median.iloc[0], z.lo.iloc[0], z.hi.iloc[0]) if len(z) else "--"
            L.append(" & ".join([BOARD_SHORT[b] if r == first else "", S.rule_style(r)[0].replace("power mean ", "power "), cp, cz, S.fmt(f.uplift_pct_median, 2),
                                 S.fmt_ci(f.feasible_frac, f.f_lo, f.f_hi)]) + r" \\")
        L.append(r"\midrule")
    L[-1] = r"\bottomrule"
    L.append(r"\end{tabular}")
    write(a.out, "tab4_summary", L, 2.5)


def table1(a):
    """Static: rules and solvers (no numbers); source text tab1_rules.tex in this directory."""
    os.makedirs(a.out, exist_ok=True)
    src = os.path.join(os.path.dirname(__file__), "tab1_rules.tex")
    with open(src) as fh, open(os.path.join(a.out, "tab1_rules.tex"), "w") as out:
        out.write(fh.read())


def main():
    p = S.parser(__doc__)
    p.add_argument("--which", default="2,3,4")
    a = p.parse_args()
    for w in a.which.split(","):
        {"1": table1, "2": table2, "3": table3, "4": table4}[w](a)


if __name__ == "__main__":
    main()
