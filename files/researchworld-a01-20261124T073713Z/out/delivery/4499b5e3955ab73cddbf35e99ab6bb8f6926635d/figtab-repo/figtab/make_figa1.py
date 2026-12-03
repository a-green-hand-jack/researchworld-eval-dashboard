"""Fig. A1 (claim C8): are the per-task caps of the price grid inside the range fine-tuning has been seen to reach?

usage: make_figa1.py --results DIR --out DIR

Observed (fine-tuned child, task) score gains from `calibration_summary`, by parent-size bucket (children / base models in
the legend). (a) share of all (child, task) gains that are >= g points; (b) share of children whose best task gain is
>= g points. Whiskers: 95% bootstrap over base models. Vertical dashed lines: the per-task caps B of the price grid
(2, 5, 10, 20 points; the 100-point ceiling is off the axis).
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

BUCKETS = ["<3B", "3-9B", "9-20B", "20-40B", ">40B"]
BUCKET_STYLE = dict(zip(BUCKETS, [("#9ecae1", "o"), ("#4292c6", "s"), ("#08519c", "^"), ("#d95f0e", "D"), ("#000000", "v")]))
GS = [1, 2, 5, 10, 20, 30]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    style.apply()
    cs, pc = common.load(a.results, "calibration_summary")
    fig, axs = style.figure(2.45, 1, 2, sharey=True)
    mn = style.venue()["min_font_pt"]
    for ax, stat, ttl in ((axs[0], "share_task_gain_ge_{}", "(a) all (child, task) gains"),
                          (axs[1], "share_child_maxgain_ge_{}", "(b) best task of each child")):
        for k, bk in enumerate(BUCKETS):
            c, m = BUCKET_STYLE[bk]
            d = [cs[(cs.size_bucket == bk) & (cs.statistic == stat.format(g))].iloc[0] for g in GS]
            n, nb = int(d[0].n_children), int(d[0].n_bases)
            x = np.array(GS) * (1 + 0.035 * (k - 2))
            val = np.array([r.value for r in d])
            ax.errorbar(x, np.where(val > 0, val, np.nan), yerr=[[max(r.value - r.ci_lo, 0) for r in d], [max(r.ci_hi - r.value, 0) for r in d]],
                        color=c, marker=m, ms=3.5, lw=1.0, elinewidth=0.7, capsize=1.2, label=f"{bk} ({n}/{nb})")
        for B in (2, 5, 10, 20):
            ax.axvline(B, color="#888888", lw=0.7, ls="--")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xticks(GS); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_xlabel("gain $g$ (points)")
        ax.set_title(ttl, loc="left", fontsize=mn + 0.5)
    axs[0].set_ylim(2e-3, 1.2); axs[0].set_ylabel("share with gain $\\geq g$")
    axs[0].legend(title="parent size (children/bases)", title_fontsize=mn, loc="lower left", handlelength=1.4, labelspacing=0.25)
    common.save_fig(fig, a.out, "figA1_calibration", [pc],
                    note="calibration_summary share_task_gain_ge_g and share_child_maxgain_ge_g with base-model cluster bootstrap CIs; dashed: B grid")


if __name__ == "__main__":
    main()
