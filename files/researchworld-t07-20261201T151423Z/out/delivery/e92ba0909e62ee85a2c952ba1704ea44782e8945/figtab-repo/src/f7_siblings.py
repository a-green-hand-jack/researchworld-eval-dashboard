"""F7 (siblings, appendix): ESS of targets that have a family sibling among the sources against targets that have none,
random-model split, all sources, k = 10 and 50, per group. Factor = exp(LOGESS with_minus_no) with its 95% family-bootstrap
CI as delivered in sibling_split.csv; the share of targets with a sibling is printed above each panel. The subset without a
sibling is 15-26% of targets, so wide intervals mean 'not detected', not 'absent'. SRS is the null control.
"""
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import style
from common import *

ROWS = [("SRS", "SRS (null control)"), ("SRS_CAL_ISO", "SRS + calibration"), ("SADE", "SADE (primary)"),
        ("BESTK", "Best-$k$ from sources†"), ("KNN_ADJ", "kNN over sources"), ("KNN_PLAIN", "kNN, unadjusted")]
KS = [(10, "o", "k = 10"), (50, "s", "k = 50")]


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    s = load(a.results, "sibling_split", a.pilot)
    s = cell(s, level="group")
    groups = [g for g in GROUPS if g in set(s["group"])]
    fig, axes = plt.subplots(1, len(groups), figsize=(style.TEXT_WIDTH, 2.3), sharey=True, sharex=True, squeeze=False)
    for ax, g in zip(axes[0], groups):
        ax.axvline(1.0, color="black", lw=0.8)
        for i, (m, _) in enumerate(ROWS):
            for j, (k, mk, _) in enumerate(KS):
                r = cell(s, group=g, method=m, k=float(k), sibling="with_minus_no", metric="LOGESS")
                if r.empty:
                    continue
                r = r.iloc[0]
                y = i + (j - 0.5) * 0.28
                lo, v, hi = np.exp([r["ci_lo"], r["value"], r["ci_hi"]])
                ax.plot([lo, hi], [y, y], color=GROUP_COLOR[g], lw=1.2)
                ax.plot(v, y, mk, color=GROUP_COLOR[g], ms=4.2, mfc=GROUP_COLOR[g] if k == 50 else "white", mew=1.0, zorder=3)
        share = cell(s, group=g, metric="SHARE_WITH_SIBLING").iloc[0]["value"]
        ax.set_xscale("log")
        ax.set_xticks([0.6, 0.8, 1, 1.25, 1.6], ["0.6", "", "1", "", "1.6"])
        ax.xaxis.set_minor_formatter(mt.NullFormatter())
        ax.minorticks_off()
        ax.set_xlim(0.55, 1.8)
        ax.set_title(GROUPS[g].replace(" (not pooled)", "") + f"\n{100 * share:.0f}% have a sibling", loc="left", fontsize=style.LABEL)
    axes[0, 0].set_yticks(range(len(ROWS)), [n for _, n in ROWS])
    axes[0, 0].set_ylim(len(ROWS) - 0.5, -0.5)
    for k, mk, lab in KS:
        axes[0, 0].plot([], [], mk, color="black", ms=4.2, mfc="black" if k == 50 else "white", mew=1.0, label=lab)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=2, frameon=False)
    fig.supxlabel("ESS(targets with a sibling among sources) / ESS(targets without), log scale", fontsize=style.LABEL)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
