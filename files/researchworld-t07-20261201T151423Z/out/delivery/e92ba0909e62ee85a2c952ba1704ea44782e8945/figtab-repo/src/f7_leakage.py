"""F7: ESS ratio at the headline cell under the family-blocked split (interp) against the random-model split
(interp_random), per method and group. A point to the right under the random split = inflation by sibling leakage.
Group rows as delivered.
"""
import matplotlib.pyplot as plt
import style
from common import *

METHODS = ["SRS_CAL_ISO", "KNN_ADJ", "BESTK", "AP", "TINY_GP", "SADE"]


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    df = load(a.results, "cells", a.pilot)
    df = cell(df, level="group", metric="ESS_RATIO", S="all", k=50)
    groups = [g for g in GROUPS if g in set(df["group"])]
    fig, axes = plt.subplots(1, len(groups), figsize=(style.TEXT_WIDTH, 2.05), sharey=True, sharex=True, squeeze=False)
    for ax, g in zip(axes[0], groups):
        for i, m in enumerate(METHODS):
            rb = cell(df, group=g, method=m, split="interp")
            rr = cell(df, group=g, method=m, split="interp_random")
            if rb.empty or rr.empty:
                continue
            rb, rr = rb.iloc[0], rr.iloc[0]
            ax.plot([rb["value"], rr["value"]], [i, i], color="#999999", lw=1.0, zorder=1)
            ax.plot([rb["ci_lo"], rb["ci_hi"]], [i - 0.12, i - 0.12], color=GROUP_COLOR[g], lw=1.2)
            ax.plot([rr["ci_lo"], rr["ci_hi"]], [i + 0.12, i + 0.12], color=GROUP_COLOR[g], lw=1.2, alpha=0.5)
            ax.plot(rb["value"], i - 0.12, "o", color=GROUP_COLOR[g], ms=4.5, zorder=3)
            ax.plot(rr["value"], i + 0.12, "o", mfc="white", color=GROUP_COLOR[g], ms=4.5, mew=1.0, zorder=3)
        ess_axis(ax, ticks=(0.25, 1, 4))
        ax.set_title(GROUPS[g].replace(" (not pooled)", ""), loc="left", fontsize=style.LABEL)
        ax.set_xlabel("ESS ratio (log)")
    axes[0, 0].set_yticks(range(len(METHODS)), [LABEL[m] + ("†" if m == "BESTK" else "") for m in METHODS])
    axes[0, 0].set_ylim(len(METHODS) - 0.5, -0.5)
    axes[0, 0].plot([], [], "o", color="black", ms=4.5, label="family-blocked split")
    axes[0, 0].plot([], [], "o", mfc="white", color="black", ms=4.5, mew=1.0, label="random-model split")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=2, frameon=False)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
