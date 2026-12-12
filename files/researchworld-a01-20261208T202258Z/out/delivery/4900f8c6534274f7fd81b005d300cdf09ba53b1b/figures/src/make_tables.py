"""T1 (rules and solvers), T2a/T2b (solver validation; baselines vs exact), T4 (H4 predictors), T5
(robustness grid of the verdict). Claims C0, C6, C4, C5.

Reads results/validation_solvers.json, results/baselines_summary.json, results/h4_summary.json,
results/verdict/*.json, results/tables/*_robustness.csv. T1 is typeset from the definitions in
experiment-repo code/README.md ("Definitions implemented") and solvers.py; it contains no results.
"""
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd

import common
import style
import tex

BOARDS = [("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")]


def t1():
    rows = [
        ("Mean", r"$\frac1m\sum_j s_j$", "closed form (knapsack)"),
        ("Weighted mean", r"$\sum_j w_j s_j$, $w_j\propto 1/\mathrm{sd}_j$, $\sum_j w_j{=}1$", "closed form (knapsack)"),
        ("Median", r"middle score (mean of the two middle ones if $m$ even)",
         r"closed form ($m$ odd), MILP"),
        ("Trimmed mean", r"mean without the $\lfloor 0.2m\rfloor$ lowest and highest scores", "exact MILP"),
        ("Minimum", r"$\min_j s_j$", "closed form"),
        ("Borda", r"models beaten, summed over tasks (ties count $\tfrac12$)", "exact MILP"),
        ("Win count", r"number of tasks on which the model is the unique best", "exact MILP"),
        ("Copeland", r"pairwise majority wins minus losses against all models", "exact MILP"),
        ("Micro mean", r"mean weighted by number of items (HELM only)", "closed form (knapsack)"),
    ]
    L = [r"\begin{tabular}{@{}l p{2.75in} l@{}}", r"\toprule",
         r"Rule & Value of model with scores $s_1,\dots,s_m$ & Exact solver \\", r"\midrule"]
    for r in rows:
        L.append(" & ".join(r) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T1", "\n".join(L) + "\n")


def t2a():
    V = json.load(open(common.RES / "validation_solvers.json"))["summary"]
    fam = [("Mean / weighted mean", "wmean"), ("Median", "median"), ("Trimmed mean", "trimmed"), ("Minimum", "min"),
           ("Borda", "borda"), ("Win count", "plurality"), ("Copeland", "copeland")]
    L = [r"\begin{tabular}{@{}l rr r@{}}", r"\toprule", r"Rule & $m$ tested & cases & agree \\", r"\midrule"]
    tot = ag = 0
    for name, key in fam:
        ks = sorted(k for k in V if k.startswith(key + "_m"))
        c = sum(V[k]["cases"] for k in ks); a = sum(V[k]["agree"] for k in ks)
        tot += c; ag += a
        ms = ",".join(k.split("_m")[1] for k in ks)
        L.append(f"{name} & {ms} & {c} & {a} \\\\")
    L += [r"\midrule", f"All & & {tot} & {ag} \\\\", r"\bottomrule", r"\end{tabular}"]
    tex.write("T2a", "\n".join(L) + "\n")


def t2b():
    S = json.load(open(common.RES / "baselines_summary.json"))
    strat = [("uniform", "U"), ("worst_first", "W"), ("greedy", "G"), ("random_k", "R")]
    L = [r"\begin{tabular}{@{}l rrrr rrrr@{}}", r"\toprule",
         r" & \multicolumn{4}{c}{HELM MMLU} & \multicolumn{4}{c}{Open LLM Leaderboard} \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
         "Rule & " + " & ".join(s[1] for _ in BOARDS for s in strat) + r" \\", r"\midrule"]
    for r in style.RULES:
        cells = [style.NAME[r]]
        for b, _ in BOARDS:
            row = next((x for x in S[b]["by_rule"] if x["rule"] == r), None)
            for key, _ in strat:
                cells.append("--" if row is None else f"{row[key + '_median_ratio']:.2f}")
        L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T2b", "\n".join(L) + "\n")


def _s2(x):
    t = f"{x:.2f}"
    return "0.00" if t == "-0.00" else tex.sgn(t)


def t4():
    S = json.load(open(common.RES / "h4_summary.json"))
    rows = [("Rule disagreement $D$", "D__dens25")] + [(f"log cost, {style.NAME[r].lower()}", f"logcost_{r}") for r in style.RULES]
    L = [r"\begin{tabular}{@{}l rrr rrr@{}}", r"\toprule",
         r" & \multicolumn{3}{c}{HELM MMLU} & \multicolumn{3}{c}{Open LLM Leaderboard} \\",
         r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
         r"Outcome & gap & full & gain & gap & full & gain \\", r"\midrule"]
    for name, key in rows:
        c = [name]
        for b, _ in BOARDS:
            e = S[b]["H4a"][key]
            c += [_s2(e['r2_gap_only']), _s2(e['r2_full']), _s2(e['gain']) + (r"$^\ast$" if e["predictive"] else "")]
        L.append(" & ".join(c) + r" \\")
        if key == "D__dens25":
            L.append(r"\midrule")
    e = {b: S[b]["H4a"]["D__dens25"]["ci95_groups_bootstrap"]["gain"] for b, _ in BOARDS}
    L.append(r"\midrule")
    L.append(r"95\% CI of gain in $D$ & \multicolumn{3}{c}{" + tex.ci(*e["helm"]) + r"} & \multicolumn{3}{c}{" + tex.ci(*e["ollb"]) + r"} \\")
    L.append(r"targets (organisations) & \multicolumn{3}{c}{" + f"{S['helm']['H4a']['n_targets']} ({S['helm']['H4a']['n_groups']})"
             + r"} & \multicolumn{3}{c}{" + f"{S['ollb']['H4a']['n_targets']} ({S['ollb']['H4a']['n_groups']})" + r"} \\")
    L.append(r"\midrule")
    cells = ["Sub-board: partial Spearman$(\\rho_1, D)$"]
    for b, _ in BOARDS:
        h = S[b].get("H4b")
        if not h:
            cells.append(r"\multicolumn{3}{c}{--}")
        else:
            cells.append(r"\multicolumn{3}{c}{" + tex.sgn(f"{h['partial_spearman_rho1_D']:.2f}") + " " + tex.ci(*h["partial_spearman_ci95"]) + "}")
    L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T4", "\n".join(L) + "\n")


def _fmt(x):
    return r"$\infty$" if x == float("inf") else f"{x:.1f}" if x < 100 else f"{x:.0f}"


def t5():
    hdr = r"$\tilde\rho$ & $\rho_{\min}$ & same & max/min & verdict"
    L = [r"\begin{tabular}{@{}l rrrr l rrrr l@{}}", r"\toprule",
         r" & \multicolumn{5}{c}{HELM MMLU} & \multicolumn{5}{c}{Open LLM Leaderboard} \\",
         r"\cmidrule(lr){2-6}\cmidrule(lr){7-11}",
         "Convention & " + " & ".join([hdr, hdr]) + r" \\", r"\midrule"]
    status = {"supported": "supp.", "refuted": "ref.", "indeterminate": "indet."}

    def vrow(label, files):
        c = [label]
        for b, _ in BOARDS:
            f = files.get(b)
            if f is None:
                c += ["--"] * 4 + ["--"]
                continue
            v = json.load(open(common.RES / "verdict" / f))
            s = v["stats"]
            c += [tex.sgn(f"{s['rho_median']:.2f}"), tex.sgn(f"{s['rho_min']:.2f}"), f"{s['same_cheapest']:.2f}",
                  _fmt(s["ratio_median"]), status[v["matters_status"]]]
        L.append(" & ".join(c) + r" \\")

    L.append(r"\multicolumn{11}{@{}l}{\emph{Bootstrap status over the contenders: supp. = supported}} \\")
    vrow(r"Headline ($\epsilon{=}0.1$, $K{=}20$, cap B)", dict(helm="helm_dedup_K20.json", ollb="ollb_dedup_K20.json"))
    for k in (10, 50):
        vrow(f"$K{{=}}{k}$", {b: f"{b}_dedup_K{k}_lite.json" for b, _ in BOARDS})
    for e in ("0", "0.5", "1"):
        vrow(f"$\\epsilon{{=}}{e}$", {b: f"{b}_dedup_K20_eps{e}_lite.json" for b, _ in BOARDS})
    vrow("no deduplication", dict(ollb="ollb_nodedup_K20.json"))
    vrow("unnormalised scores", dict(ollb="ollbraw_dedup_K20.json"))
    L.append(r"\midrule")
    L.append(r"\multicolumn{11}{@{}l}{\emph{Point verdict by cap family and currency (K = 20, $\epsilon{=}0.1$)}} \\")
    caps = [("A", "A (no cap)"), ("Bp", "B$'$"), ("B", "B"), ("C", "C"), ("D", "D")]
    R = {b: pd.read_csv(common.RES / "tables" / f"{b}_dedup_robustness.csv") for b, _ in BOARDS}
    vlab = {"matters": "matters", "mixed": "mixed", "matters little": "little"}
    for cur, cname in (("raw", "points"), ("sd", "field-SD")):
        for cap, lab in caps:
            c = [f"cap {lab}, {cname}"]
            for b, _ in BOARDS:
                g = R[b][(R[b].cap == cap) & (R[b].currency == cur)]
                if g.empty:
                    c += ["--"] * 4 + ["--"]
                    continue
                g = g.iloc[0]
                c += [tex.sgn(f"{g.rho_median:.2f}"), tex.sgn(f"{g.rho_min:.2f}"), f"{g.same_cheapest:.2f}",
                      _fmt(g.ratio_median), vlab[g.verdict]]
            L.append(" & ".join(c) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T5", "\n".join(L) + "\n")


def main():
    t1(); t2a(); t2b(); t4(); t5()


if __name__ == "__main__":
    main()
