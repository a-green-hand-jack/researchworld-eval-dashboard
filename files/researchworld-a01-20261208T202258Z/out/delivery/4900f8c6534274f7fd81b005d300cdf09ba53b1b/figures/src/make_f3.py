"""F3 (claim C3): share of the 20 contenders that can rank first within a budget of B points.

Reads results/raw/{helm,ollb}_dedup_K20.csv.gz (cap B, raw points, k = m; share(B) = fraction of
contenders whose cost-to-#1 is <= B, exact) and results/verdict/*.json (margin of victory per rule:
cost of the cheapest non-leader contender). Checked against results/tables/*_reachable.csv.
Ticks on the lower axis mark each rule's margin of victory. Symlog x axis: linear below 1 point.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

import common
import style

style.apply()
LIN = 1.0


def share_curve(costs):
    c = np.sort(costs[~np.isnan(costs)])
    n = len(costs)
    x = np.concatenate([[0], c, [1e4]])
    y = np.concatenate([[0], np.arange(1, len(c) + 1), [len(c)]]) / n
    return x, y


def check_against_table(board, m):
    t = pd.read_csv(common.RES / "tables" / f"{board}_dedup_reachable.csv")
    t = t[(t.cap == "B") & (t.currency == "raw")]
    for r in m.columns:
        for _, row in t[t.rule == r].iterrows():
            ours = np.mean(m[r].values <= row.budget + 1e-9)
            assert abs(ours - row.share_reaching_first) < 1e-9, (board, r, row.budget, ours)


def panel(ax, strip, board, title, xmax, ticks):
    m = common.matrix(board)
    check_against_table(board, m)
    v = common.verdict(board)
    for r in m.columns:
        x, y = share_curve(m[r].values)
        ax.step(x, y, where="post", color=style.COLOR[r], ls=style.LINESTYLE[r], lw=1.1)
        mov = v["margin_of_victory_points"][r]
        strip.plot([mov], [style.RULES.index(r)], marker=style.MARKER[r], ms=4, color=style.COLOR[r],
                   mec="white", mew=0.3, ls="")
    strip.set_ylim(len(style.RULES) - 0.4, -0.6)
    strip.set_yticks([])
    strip.set_xlabel("budget $B$ (points)")
    strip.grid(axis="y", linewidth=0.3)
    strip.spines["left"].set_visible(False)
    for a in (ax, strip):
        a.set_xscale("symlog", linthresh=LIN, linscale=0.4)
        a.set_xlim(0, xmax)
        a.set_xticks([0] + ticks)
        a.set_xticklabels(["0"] + [f"{t:g}" for t in ticks])
        a.minorticks_off()
    ax.set_ylim(-0.02, 1.02)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0", "", "0.5", "", "1"])
    ax.set_title(title, loc="left")
    ax.tick_params(labelbottom=False)


def main():
    fig, axes = plt.subplots(2, 2, figsize=(style.TEXTWIDTH_IN, 3.7), sharey="row",
                             layout="constrained", gridspec_kw={"height_ratios": [4, 1.5]})
    panel(axes[0, 0], axes[1, 0], "helm", "HELM MMLU", 600, [1, 10, 100])
    panel(axes[0, 1], axes[1, 1], "ollb", "Open LLM Leaderboard", 100, [1, 10, 50])
    axes[0, 0].set_ylabel("share of contenders\nable to rank first")
    axes[1, 0].set_ylabel("margin of\nvictory", rotation=0, ha="right", va="center", fontsize=style.MIN_PT)
    h = [Line2D([], [], color=style.COLOR[r], ls=style.LINESTYLE[r], label=style.NAME[r]) for r in style.RULES]
    fig.legend(handles=h, loc="outside lower center", ncol=4, frameon=False, columnspacing=1.2,
               handletextpad=0.4)
    common.save(fig, "F3")


if __name__ == "__main__":
    main()
