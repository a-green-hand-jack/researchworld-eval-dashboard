"""Fig. A2 (E6): what first place costs when scores are noisy.

usage: make_figa2.py --results DIR --out DIR

From `e6_confidence`: per rule, the median least total boost (points, no cap, own incumbent) over 30 targets of the
sub-board of the 60 best models (a) with no safety margin (open marker; the price on the point estimates), (b) with the
smallest margin c (in standard deviations of the target-minus-incumbent score difference, c = 0..4) at which the plan
makes the target first with probability >= 0.9 in a Monte-Carlo noise model (filled marker; median over the targets that
reach 0.9 with c <= 4, their number in the label). `median` on HELM reaches 0.9 for no target with c <= 4: no filled marker.
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

RULES = ["mean", "zmean", "median", "min"]
SHORT = {"mean": "mean", "zmean": "z-score mean", "median": "median", "min": "min"}
TITLE = {"helm": "HELM MMLU ($m{=}57$, 60 best models)", "m39": "OLLB sub-tasks ($m{=}39$, 60 best models)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    style.apply()
    e, p = common.load(a.results, "e6_confidence")
    fig, axs = style.figure(1.85, 1, 2, sharey=True)
    mn = style.venue()["min_font_pt"]
    y = np.arange(len(RULES))[::-1]
    for ax, board in zip(axs, ["helm", "m39"]):
        for yy, r in zip(y, RULES):
            q = e[(e.board == board) & (e.rule == r)].iloc[0]
            col = style.RULE_STYLE[r]["color"]
            ax.plot(q.median_depth_c0, yy, marker="o", mfc="white", color=col, ms=5, ls="none", mew=1.1)
            if q.share_reaching_p90 > 0:
                ax.plot([q.median_depth_c0, q.median_depth_at_p90], [yy, yy], color=col, lw=1.0)
                ax.plot(q.median_depth_at_p90, yy, marker="o", color=col, ms=5, ls="none")
                n = int(round(q.share_reaching_p90 * q.n_targets))
                ax.text(q.median_depth_at_p90 * 1.25, yy, f"×{q.median_ratio:.1f}, $c{{=}}{q.median_c_needed:g}$" + (f" ({n}/{int(q.n_targets)})" if n < q.n_targets else ""),
                        va="center", fontsize=mn)
            else:
                ax.text(q.median_depth_c0 * 1.25, yy, "0/30 reach 0.9", va="center", fontsize=mn)
        ax.set_xscale("log"); ax.set_xlim(3, 4000)
        ax.set_xticks([10, 100, 1000]); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(TITLE[board], loc="left", fontsize=mn + 0.5)
        ax.set_xlabel("total boost (points)")
        ax.grid(axis="y", visible=False)
    axs[0].set_yticks(y); axs[0].set_yticklabels([SHORT[r] for r in RULES]); axs[0].set_ylim(-0.6, len(RULES) - 0.4)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", mfc="white", color="k", ls="none", label="no margin ($c{=}0$)"),
                        Line2D([], [], marker="o", color="k", ls="none", label="first with probability $\\geq 0.9$ (margin $c$ standard deviations)")],
               loc="outside lower center", ncol=2, columnspacing=1.2)
    common.save_fig(fig, a.out, "figA2_confidence", [p],
                    note="e6_confidence: median_depth_c0 (open) and median_depth_at_p90 (filled); ratio and median c needed in the label; "
                         "targets that never reach 0.9 for c<=4 are excluded from the filled median")


if __name__ == "__main__":
    main()
