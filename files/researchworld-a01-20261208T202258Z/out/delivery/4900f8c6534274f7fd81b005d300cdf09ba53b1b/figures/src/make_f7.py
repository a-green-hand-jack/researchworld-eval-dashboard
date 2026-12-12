"""F7 (claim C5): (a, b) probability that the target ranks first under score noise vs the margin eps used
in the optimisation; (c) cost under spillover between tasks.

Reads results/noise_{helm,ollb}.csv.gz (E7: per target, rule, eps: exact cost at that margin and P1 over
2000 bootstrap draws) and results/spillover_ollb.csv.gz, results/spillover_summary.json (E8, OLLB,
continuous rules; lambda = 0 is the main solver).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import common
import style

EPS = ["0.0", "0.1", "0.25", "0.5", "1.0", "2.0", "4.0"]


def main():
    style.apply()
    fig, axs = plt.subplots(1, 3, figsize=(5.5, 2.5))
    fig.subplots_adjust(left=0.085, right=0.985, top=0.83, bottom=0.34, wspace=0.38)
    for ax, (b, name) in zip(axs[:2], [("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")]):
        d = pd.read_csv(common.RES / f"noise_{b}.csv.gz")
        d["eps_label"] = d.eps_label.astype(str)
        d = d[d.eps_label.isin(EPS)]
        for r in style.RULES:
            g = d[d.rule == r]
            if g.empty:
                continue
            med = g.groupby("eps_label").P1.median().reindex(EPS)
            ax.plot(range(len(EPS)), med.values, color=style.COLOR[r], marker=style.MARKER[r], ls=style.LINESTYLE[r],
                    ms=3.5, lw=1.0, label=style.NAME[r])
        ax.axhline(0.95, color=style.MUTED, lw=0.7, ls=":")
        ax.set_xticks(range(len(EPS)), ["0", "0.1", "0.25", "0.5", "1", "2", "4"])
        ax.set_ylim(-0.03, 1.03)
        ax.set_xlabel("margin $\\epsilon$ (points)")
        nt = d.target.nunique()
        ax.set_title(f"{name}\n{nt} targets", fontsize=style.MIN_PT + 1)
    axs[0].set_ylabel("median $P$(target ranks first)")
    ax = axs[2]
    sp = pd.read_csv(common.RES / "spillover_ollb.csv.gz")
    S = json.load(open(common.RES / "spillover_summary.json"))
    lams = sorted(sp.lam.unique())
    for r in ["mean", "zmean", "trimmed", "median", "min"]:
        g = sp[sp.rule == r]
        med = [np.nanmedian(g[g.lam == l].cost) for l in lams]
        for l, m in zip(lams, med):  # consistency with analysis's own summary
            assert abs(m - S["by_lambda"][str(l)]["median_cost_by_rule"][r]) < 1e-6, (r, l)
        ax.plot(lams, med, color=style.COLOR[r], marker=style.MARKER[r], ls=style.LINESTYLE[r], ms=3.5, lw=1.0)
    ax.set_yscale("log")
    ax.set_xticks(lams)
    ax.set_yticks([5, 10, 20, 30], ["5", "10", "20", "30"])
    ax.minorticks_off()
    ax.set_xlabel("spillover strength $\\lambda$")
    ax.set_ylabel("median cost (points)")
    ax.set_title("OLLB, spillover\n20 targets", fontsize=style.MIN_PT + 1)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, handletextpad=0.3, columnspacing=0.8,
               bbox_to_anchor=(0.5, 0.0))
    common.save(fig, "F7")
    plt.close(fig)


if __name__ == "__main__":
    main()
