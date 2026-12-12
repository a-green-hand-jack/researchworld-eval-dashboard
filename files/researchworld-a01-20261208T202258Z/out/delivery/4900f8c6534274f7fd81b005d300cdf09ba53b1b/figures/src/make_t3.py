"""T3a (investment size per rule) and T3b (verdict statistics): claims C1, C2, C3.

Reads results/raw/*_dedup_K20.csv.gz (cap B, raw points, k = m, 20 contenders) and
results/verdict/*_dedup_K20.json. Writes figures/T3a.tex and figures/T3b.tex (tabular fragments).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

import common
import style
import tex

BOARDS = [("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")]


def t3a():
    cols = {}
    for b, _ in BOARDS:
        h, kmax = common.headline(b)
        v = common.verdict(b)
        piv = h.pivot(index="target", columns="rule", values="points")
        br = h.pivot(index="target", columns="rule", values="breadth")
        for r in style.RULES:
            med = float(np.nanmedian(piv[r]))
            # consistency with the analysis role's own figure of the same statistic
            assert abs(med - v["median_cost_by_rule"][r]) < 1e-6, (b, r)
            cols[(b, r)] = (med, float(np.nanmin(piv[r])), float(np.nanmax(piv[r])),
                            float(np.nanmedian(br[r])), v["margin_of_victory_points"][r])
    lines = [r"\begin{tabular}{@{}l rrr r rrr r@{}}", r"\toprule",
             r" & \multicolumn{4}{c}{HELM MMLU} & \multicolumn{4}{c}{Open LLM Leaderboard} \\",
             r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
             r"Rule & median & range & tasks & margin & median & range & tasks & margin \\",
             r"\midrule"]
    for r in style.RULES:
        row = [style.NAME[r]]
        for b, _ in BOARDS:
            med, lo, hi, k, mov = cols[(b, r)]
            row += [tex.num(med), f"{tex.num(lo)}--{tex.num(hi)}", f"{k:g}", tex.num(mov)]
        lines.append(" & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T3a", "\n".join(lines) + "\n")


def t3b():
    rows = [("Median pairwise Spearman $\\rho$ across rules", "rho_median", "ci"),
            ("Smallest pairwise $\\rho$", "rho_min", "ci"),
            ("Share of rule pairs with the same cheapest contender", "same_cheapest", "ci"),
            ("Median max/min cost ratio over contenders", "ratio_median", "ci"),
            ("\\quad same, minimum cost floored at 1 point", "ratio_median", "floor"),
            ("Contenders whose frontiers cross (share)", "cross_share", "h2"),
            ("Cheapest rule in points $\\neq$ cheapest in tasks (share)", "cheapest_differs_share", "h2")]
    vs = {b: common.verdict(b) for b, _ in BOARDS}
    lines = [r"\begin{tabular}{@{}lcc@{}}", r"\toprule",
             r"Statistic & HELM MMLU & Open LLM Leaderboard \\", r"\midrule"]
    for label, key, kind in rows:
        cells = []
        for b, _ in BOARDS:
            v = vs[b]
            if kind == "ci":
                nd = 1 if key == "ratio_median" else 2
                cells.append(tex.sgn(f"{v['stats'][key]:.{nd}f}") + f" {tex.ci(*v['ci95'][key], nd=nd)}")
            elif kind == "floor":
                cells.append(f"{v['stats_ratio_floor1pt'][key]:.1f}")
            else:
                cells.append(f"{v['h2'][key]:.2f}")
        lines.append(f"{label} & " + " & ".join(cells) + r" \\")
    lines.append(r"\midrule")
    lines.append("Verdict (pre-registered thresholds) & " + " & ".join(vs[b]["verdict"] for b, _ in BOARDS) + r" \\")
    lines.append("Resamples of the contenders giving ``matters'' & " + " & ".join(
        f"{100 * vs[b]['bootstrap_verdict_share']['matters']:.1f}\\% ({vs[b]['matters_status']})" for b, _ in BOARDS) + r" \\")
    lines.append("\\quad under stricter / more lenient thresholds & " + " & ".join(
        f"{vs[b]['threshold_sensitivity']['stricter']} / {vs[b]['threshold_sensitivity']['more_lenient']}"
        for b, _ in BOARDS) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T3b", "\n".join(lines) + "\n")


def t3c():
    """Investment on meaning-giving scales: field-SD units, share of headroom, multiples of observed gains."""
    vs = {b: common.verdict(b) for b, _ in BOARDS}
    lines = [r"\begin{tabular}{@{}l rr rrrr@{}}", r"\toprule",
             r" & \multicolumn{2}{c}{HELM MMLU} & \multicolumn{4}{c}{Open LLM Leaderboard} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-7}",
             r"Rule & SD units & headroom & SD units & headroom & $\times$ med.\ gain & $\times$ q90 gain \\",
             r"\midrule"]
    for r in style.RULES:
        h = vs["helm"]["size"][r]; o = vs["ollb"]["size"][r]
        lines.append(" & ".join([style.NAME[r], tex.num(h["sdunits_median"]), f"{100 * h['headroom_share_median']:.0f}\\%",
                                 tex.num(o["sdunits_median"]), f"{100 * o['headroom_share_median']:.0f}\\%",
                                 tex.num(o["in_median_finetune_gains"]), tex.num(o["in_q90_finetune_gains"])]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    tex.write("T3c", "\n".join(lines) + "\n")


if __name__ == "__main__":
    t3a()
    t3b()
    t3c()
