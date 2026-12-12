"""F2 (claim C2): breadth-depth frontiers C_f(t;k), min points using <= k tasks, per rule.

Reads results/raw/{helm,ollb}_dedup_K20.csv.gz (cap B, raw points). A curve starts at the smallest
breadth at which ranking first is feasible under the caps (no point is drawn where infeasible).
Main figure: the contenders at fixed official ranks 2, 10 and 20 (fixed in advance, not picked for
showing crossings); the appendix figures show all 20 contenders of each board.
Symlog y axis: linear below 0.1 point.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import common
import style

style.apply()
LIN = 0.1
MAIN_RANKS = [1, 9, 19]  # rank_official is 0-based: current #2, #10, #20


def frontier(d, rank, rule):
    f = d[(d.rank_official == rank) & (d.rule == rule) & (d.cap == "B") & (d.currency == "raw")]
    f = f.sort_values("k")
    f = f[f.points.notna() & (f.status != 2)]
    return f.k.values, f.points.values


def draw(ax, d, rank, board):
    for r in style.RULES:
        k, c = frontier(d, rank, r)
        if len(k) == 0:
            continue
        ax.plot(k, c, color=style.COLOR[r], ls=style.LINESTYLE[r], lw=1.0, marker=style.MARKER[r],
                ms=2.6, mec="none", drawstyle="steps-post")
    ax.set_yscale("symlog", linthresh=LIN, linscale=0.35)
    ax.set_ylim(-0.03, 700 if board == "helm" else 80)
    ax.set_yticks([0, 0.1, 1, 10, 100] if board == "helm" else [0, 0.1, 1, 10])
    ax.set_yticklabels(["0", "0.1", "1", "10", "100"] if board == "helm" else ["0", "0.1", "1", "10"])
    ax.minorticks_off()
    if board == "helm":
        ax.set_xscale("log")
        ax.set_xticks([1, 3, 10, 30, 57])
        ax.set_xticklabels(["1", "3", "10", "30", "57"])
        ax.set_xlim(0.8, 70)
    else:
        ax.set_xticks(range(1, 7))
        ax.set_xlim(0.7, 6.4)
    ax.minorticks_off()


def title(d, rank):
    return f"#{rank + 1}"


def legend(fig, y):
    h = [Line2D([], [], color=style.COLOR[r], ls=style.LINESTYLE[r], marker=style.MARKER[r], ms=3,
                mec="none", label=style.NAME[r]) for r in style.RULES]
    fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, columnspacing=1.2,
               handletextpad=0.4, bbox_to_anchor=(0.5, y))


def main_figure():
    fig, axes = plt.subplots(2, 3, figsize=(style.TEXTWIDTH_IN, 3.7), sharex="row", sharey="row")
    for i, (board, label) in enumerate([("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")]):
        d = common.raw(board)
        for j, rank in enumerate(MAIN_RANKS):
            ax = axes[i, j]
            draw(ax, d, rank, board)
            ax.set_title(f"{label}: contender {title(d, rank)}" if j == 0 else f"contender {title(d, rank)}",
                         loc="left", fontsize=style.MIN_PT)
            if j == 0:
                ax.set_ylabel("points to rank first")
            if i == 1:
                ax.set_xlabel("tasks raised, at most $k$")
    legend(fig, -0.01)
    fig.tight_layout(rect=(0, 0.09, 1, 1), w_pad=0.8, h_pad=0.8)
    common.save(fig, "F2")


def appendix_figure(board, label, name):
    d = common.raw(board)
    fig, axes = plt.subplots(5, 4, figsize=(style.TEXTWIDTH_IN, 7.4), sharex=True, sharey=True)
    for rank, ax in enumerate(axes.flat):
        draw(ax, d, rank, board)
        ax.set_title(f"contender {title(d, rank)}", loc="left", fontsize=style.MIN_PT)
        if rank % 4 == 0:
            ax.set_ylabel("points")
        if rank >= 16:
            ax.set_xlabel("tasks raised, $\\leq k$")
    legend(fig, -0.005)
    fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=0.5, h_pad=0.6)
    common.save(fig, name)


if __name__ == "__main__":
    main_figure()
    appendix_figure("helm", "HELM MMLU", "FA_F2_helm")
    appendix_figure("ollb", "Open LLM Leaderboard", "FA_F2_ollb")
