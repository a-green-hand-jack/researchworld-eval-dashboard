"""(E1, claim C1): gap = reported minus fresh accuracy of the searched winner, in points, against K and against n.
Source: results/cells_real.csv, pool C, random search, rows protocol == naive. The gap columns are the analysis role's (mean and 95 % CI over replicates)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

ARM, POOL, PROC = "real", "C", "random"   # pool C = A + demo-prefixed A + B (176 configs): the largest K range
FILE = f"cells_{ARM}.csv"


def select(df, proc=PROC):
    d = df[(df.protocol == "naive") & (df.search_proc == proc) & (df.pool == POOL)]
    d = d.sort_values("alpha").drop_duplicates(["pool", "n", "K"], keep="first")   # gap does not depend on alpha
    return d


def draw(ax, d, xcol, gcol, xlabel, ticks, direct=True):
    vals = sorted(d[gcol].unique())
    cols = plt.cm.viridis(np.linspace(0.0, 0.85, len(vals)))
    for i, v in enumerate(vals):
        g = d[d[gcol] == v].sort_values(xcol)
        ax.errorbar(g[xcol], pts(g.gap_mean), yerr=[pts(g.gap_mean - g.gap_lo), pts(g.gap_hi - g.gap_mean)], color=cols[i],
                    marker=style.MARKERS[i % 7], ls=style.LINES[i % 6], lw=1.0, ms=3, capsize=1.2, elinewidth=0.6,
                    label=None if direct else f"{gcol}={v}")
        if direct:
            ax.annotate(f"{gcol}={v}", (g[xcol].iloc[-1], pts(g.gap_mean.iloc[-1])), xytext=(3, 0), textcoords="offset points",
                        fontsize=style.MIN_PT, color="black", va="center")
    ax.set_xscale("log", base=2 if xcol == "K" else 10); ax.set_xticks(ticks); ax.set_xticklabels([str(t) for t in ticks])
    ax.minorticks_off(); ax.set_xlabel(xlabel); ax.axhline(0, color="black", lw=0.6)
    se = pts(d.truth_se.iloc[0])
    ax.axhspan(-se, se, color="0.85", zorder=0)
    ax.set_xlim(ticks[0] / 1.15, ticks[-1] * (2.4 if direct else 1.15))
    if not direct:
        ax.legend(ncol=2, loc="upper right", columnspacing=0.8, handletextpad=0.4)


def main():
    style.apply()
    df = read(FILE); d = select(df)
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.3), sharey=True, layout="constrained")
    draw(axs[0], d, "K", "n", "configs evaluated K", sorted(d.K.unique())); axs[0].set_ylabel("reported $-$ fresh accuracy (points)")
    draw(axs[1], d, "n", "K", "search questions n", sorted(d.n.unique()), direct=False)
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)")
    plotted = d[["src_row", "pool", "search_proc", "n", "K", "gap_mean", "gap_lo", "gap_hi", "truth_se"]].assign(src_file=FILE)
    save_figure(fig, "fig_E1_gap", plotted, [FILE])


if __name__ == "__main__":
    main()
