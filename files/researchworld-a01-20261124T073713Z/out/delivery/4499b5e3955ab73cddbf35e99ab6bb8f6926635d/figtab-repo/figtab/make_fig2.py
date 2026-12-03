"""Fig. 2 (price map; claim C1/C2/C5): the rule changes the price by an order of magnitude, targeting helps only the non-mean rules.

usage: make_fig2.py --results DIR --out DIR

Per board and rule: median (dot) and interquartile range (bar) over the top-30 targets (init_rank <= 30 under
the official rule, HELM included) of (top) the least total boost to first place in points with every ceiling
at 100 points and the target's own incumbent, (bottom) the targeting multiplier = price of the best uniform
plan / price of the optimal plan. Targets that are already first cost 0 and have no place on a log axis; they
are left out of both rows and counted in the provenance note. `ollb_sub` has the flat mean ('mean') and the official
hierarchical mean ('meanh', the board's own scoring rule).
"""
import argparse
import json
import os

import matplotlib.ticker
import numpy as np

import common
import style

BOARDS = ["helm_mmlu", "ollb_bench", "ollb_sub"]
RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
SHORT = {"mean": "mean", "zmean": "z-score mean", "meanh": "mean (official)", "median": "median", "min": "min",
         "borda": "Borda", "plurality": "plurality", "copeland": "Copeland"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    style.apply()
    pr, p = common.load(a.results, "price")
    top = pr[(pr.init_rank <= 30) & (pr.incumbent == "own") & (pr.B == pr.B.max())]
    fig, axs = style.figure(3.15, 2, 3)
    mn = style.venue()["min_font_pt"]
    counts = {}
    for j, board in enumerate(BOARDS):
        rules = RULES + (["meanh"] if board == "ollb_sub" else [])
        d = top[top.board == board]
        y = np.arange(len(rules))[::-1] + (1 if board != "ollb_sub" else 0)
        for i, col in enumerate(["depth_star", "targeting_mult"]):
            ax = axs[i, j]
            for yy, r in zip(y, rules):
                g = d[(d.rule == r)]
                g = g[g.feasible_depth.astype(bool) & (g.depth_star > 0)]
                v = g[col].replace(np.inf, np.nan).dropna().values
                counts[f"{board}/{r}"] = dict(n_top30=int(d[d.rule == r].target.nunique()), n_positive_price=int(len(g)))
                if len(v) == 0:
                    continue
                st = style.RULE_STYLE[r]
                q1, med, q3 = np.quantile(v, [.25, .5, .75])
                ax.plot([q1, q3], [yy, yy], color=st["color"], lw=2.2, solid_capstyle="butt", alpha=0.55)
                ax.plot(med, yy, marker=st["marker"], color=st["color"], ms=4.5, ls="none",
                        mfc="white" if r == "meanh" else st["color"], mew=1.0)
            ax.set_xscale("log")
            ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
            ax.set_ylim(-0.6, 7.6)
            ax.set_yticks(y)
            ax.set_yticklabels([SHORT[r] if board != "ollb_sub" or r != "mean" else "mean (flat)" for r in rules]
                               if board != "ollb_bench" else [])
            ax.grid(axis="y", visible=False)
            if i == 1:
                ax.axvline(1, color="k", lw=0.8)
        axs[0, j].set_title(style.BOARD_LABEL[board], loc="left", fontsize=mn + 0.5)
        axs[0, j].set_xlim(0.5, 1500)
        axs[0, j].set_xticks([1, 10, 100, 1000])
        axs[1, j].set_xlim(0.8, 60)
        axs[1, j].set_xticks([1, 3, 10, 30])
        axs[0, j].set_xlabel("total boost (points)")
        axs[1, j].set_xlabel("targeting multiplier")
        axs[0, j].tick_params(labelbottom=True)
    common.save_fig(fig, a.out, "fig2_pricemap", [p],
                    note="top-30 targets by official rank, own incumbent, all ceilings 100 points; dot = median, bar = IQR over "
                         "targets with a positive price; counts in fig2_pricemap.counts.json; targeting_mult = best uniform plan / optimum")
    json.dump(counts, open(os.path.join(a.out, "fig2_pricemap.counts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
