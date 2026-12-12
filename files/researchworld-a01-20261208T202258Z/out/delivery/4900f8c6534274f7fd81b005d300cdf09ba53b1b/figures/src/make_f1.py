"""F1 (claim C1): cost-to-#1 of every contender under every rule, per board.

Reads results/raw/{helm,ollb}_dedup_K20.csv.gz (cap B, raw points, k = m).
Rows are the 20 contenders ordered by current rank on the board's official aggregate; one marker per
rule; a thin segment spans the cheapest and dearest rule for that target. Symlog axis: linear below
0.1 point (cost 0 = already wins by the margin), logarithmic above.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import numpy as np

import common
import style
from matplotlib.lines import Line2D

style.apply()
LIN = 0.1


def panel(ax, board, title, xmax, ticks):
    m = common.matrix(board)
    n = len(m)
    y = np.arange(n)
    lo, hi = m.min(axis=1), m.max(axis=1)
    ax.hlines(y, lo, hi, color="#BBBBBB", lw=0.8, zorder=1)
    for r in m.columns:
        ax.scatter(m[r], y, s=16, marker=style.MARKER[r], color=style.COLOR[r],
                   edgecolor="white", linewidth=0.3, zorder=3, label=style.NAME[r])
    ax.set_xscale("symlog", linthresh=LIN, linscale=0.35)
    ax.set_xlim(-0.03, xmax)
    ax.set_xticks([0] + ticks)
    ax.set_xticklabels(["0"] + [f"{t:g}" for t in ticks])
    ax.minorticks_off()
    ax.set_yticks(y)
    ax.set_yticklabels([str(i + 1) for i in y])
    ax.set_ylim(n - 0.4, -0.8)
    ax.grid(axis="y", linewidth=0.3)
    ax.set_title(title, loc="left")
    ax.set_xlabel("points to rank first")


def main():
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXTWIDTH_IN, 3.9), sharey=True)
    panel(axes[0], "helm", "HELM MMLU (57 subjects)", 700, [0.1, 1, 10, 100])
    panel(axes[1], "ollb", "Open LLM Leaderboard (6 tasks)", 80, [0.1, 1, 10])
    axes[0].set_ylabel("contender, by current rank")
    h = [Line2D([], [], marker=style.MARKER[r], color=style.COLOR[r], ls="", ms=4.5,
                markeredgecolor="white", markeredgewidth=0.3, label=style.NAME[r]) for r in style.RULES]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, columnspacing=1.2,
               handletextpad=0.2, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.1, 1, 1), w_pad=1.0)
    common.save(fig, "F1")


if __name__ == "__main__":
    main()
