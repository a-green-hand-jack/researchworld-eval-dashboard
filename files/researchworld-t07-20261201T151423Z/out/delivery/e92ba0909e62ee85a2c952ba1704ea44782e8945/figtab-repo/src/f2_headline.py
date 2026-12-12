"""F2 (a: methods, b: decomposition = F3): ESS ratio (method ESS / k) at the headline cell.

Headline cell: split interp (family-blocked), S = all, k = 50. Group rows of cells.csv
(level == 'group') are plotted as delivered: geometric mean over benchmarks, family-bootstrap CI.
Panel (b) is claim C (selection only / estimator only / both against SRS).
"""
import matplotlib.pyplot as plt
import style
from common import *

# the three comparisons the story turns on (SRS + calibration, SRS + difference estimator, Best-k) sit
# next to SADE; Best-k is marked as exploratory (not pre-registered)
PANEL_A = ["SRS", "SRS_CAL_ISO", "SRS_DIFF", "SADE", "BESTK", "KNN_ADJ", "AP", "TINY_GP", "METABENCH",
           "ASSESSOR", "SRC_MEAN"]
A_LABEL = {"SRS_DIFF": "SRS + difference est.", "BESTK": "Best-$k$ from sources†"}
PANEL_B = ["SRS", "SADE_SEL_MEAN", "SRS_DIFF", "SADE"]
B_LABEL = {"SRS_DIFF": "SRS + difference est.", "SADE_SEL_MEAN": "Selection only"}


def draw(ax, df, methods, groups, labels=None):
    off = dict(zip(groups, [(-0.2, 0.2) if len(groups) == 2 else (-0.25, 0, 0.25)][0]))
    for g in groups:
        for _, r in df[df["group"] == g].iterrows():
            if r["method"] not in methods:
                continue
            y = methods.index(r["method"]) + off[g]
            c, mfc = GROUP_COLOR[g], ("white" if g == "low_signal" else GROUP_COLOR[g])
            ax.plot([r["ci_lo"], r["ci_hi"]], [y, y], color=c, lw=1.3, solid_capstyle="butt")
            ax.plot(r["value"], y, GROUP_MARKER[g], color=c, ms=4.5, mfc=mfc, mew=1.0)
    labels = labels or {}
    ax.set_yticks(range(len(methods)), [labels.get(m, LABEL[m]) for m in methods])
    for t, m in zip(ax.get_yticklabels(), methods):
        if m == "SADE":
            t.set_fontweight("bold")
    ax.set_ylim(len(methods) - 0.5, -0.5)


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    df = cell(load(a.results, "cells", a.pilot), level="group", metric="ESS_RATIO", **HEADLINE)
    groups = [g for g in GROUPS if g in set(df["group"])]
    n = {g: (int(df[df["group"] == g]["n_families"].iloc[0]), int(df[df["group"] == g]["n_benchmarks"].iloc[0]))
         for g in groups}
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(style.TEXT_WIDTH, 3.45),
                                   gridspec_kw=dict(height_ratios=[len(PANEL_A), len(PANEL_B)]))
    draw(ax1, df, PANEL_A, groups, A_LABEL)
    draw(ax2, df, PANEL_B, groups, B_LABEL)
    for ax in (ax1, ax2):
        ess_axis(ax)
    ax1.set_title("(a) Methods", loc="right", fontsize=style.LABEL, pad=2)
    ax2.set_title("(b) Where the gain comes from", loc="right", fontsize=style.LABEL, pad=2)
    ax2.set_xlabel("ESS ratio (method ESS / $k$), log scale")
    for g in groups:
        ax1.plot([], [], GROUP_MARKER[g], color=GROUP_COLOR[g], ms=4.5,
                 mfc="white" if g == "low_signal" else GROUP_COLOR[g],
                 label=GROUPS[g])
    ax1.tick_params(labelbottom=True)
    ax1.legend(loc="upper left", frameon=False, handletextpad=0.2, labelspacing=0.3, borderaxespad=0.2)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
