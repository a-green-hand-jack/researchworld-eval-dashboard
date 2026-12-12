"""F7 (paired): effect of the random-model split on a method's ESS, as the paired factor
exp(LOGESS diff) = ESS(random-model split) / ESS(family-blocked split), per group, k = 10 and 50, all sources.
Values and 95% family-bootstrap CIs are the delivered `R_*_random_minus_blocked` contrasts (LOGESS), exponentiated.
SRS carries no source information, so its factor is the null control: how far from 1 a no-effect method lands.
"""
import numpy as np
import matplotlib.pyplot as plt
import style
from common import *

ROWS = [("SRS", "SRS (null control)"), ("SRS_CAL_ISO", "SRS + calibration"), ("SRS_DIFF", "SRS + difference est."),
        ("SADE", "SADE (primary)"), ("BESTK", "Best-$k$ from sources†")]
KS = [(10, "o", "k = 10"), (50, "s", "k = 50")]


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    df = cell(load(a.results, "contrasts", a.pilot), level="group", metric="LOGESS", S="all")
    groups = [g for g in GROUPS if g in set(df["group"])]
    fig, axes = plt.subplots(1, len(groups), figsize=(style.TEXT_WIDTH, 2.0), sharey=True, sharex=True, squeeze=False)
    for ax, g in zip(axes[0], groups):
        ax.axvline(1.0, color="black", lw=0.8)
        for i, (m, _) in enumerate(ROWS):
            for j, (k, mk, _) in enumerate(KS):
                r = cell(df, group=g, contrast=f"R_{m}_random_minus_blocked", k=k)
                if r.empty:
                    continue
                r = r.iloc[0]
                y = i + (j - 0.5) * 0.28
                lo, v, hi = np.exp([r["ci_lo"], r["diff"], r["ci_hi"]])
                ax.plot([lo, hi], [y, y], color=GROUP_COLOR[g], lw=1.2)
                ax.plot(v, y, mk, color=GROUP_COLOR[g], ms=4.2, mfc=GROUP_COLOR[g] if k == 50 else "white", mew=1.0, zorder=3)
        ax.set_xscale("log")
        ax.set_xticks([0.95, 1, 1.1, 1.2], ["0.95", "1", "1.1", "1.2"])
        ax.minorticks_off()
        ax.set_xlim(0.94, 1.25)
        ax.set_title(GROUPS[g].replace(" (not pooled)", ""), loc="left", fontsize=style.LABEL)
    axes[0, 0].set_yticks(range(len(ROWS)), [n for _, n in ROWS])
    axes[0, 0].set_ylim(len(ROWS) - 0.5, -0.5)
    for k, mk, lab in KS:
        axes[0, 0].plot([], [], mk, color="black", ms=4.2, mfc="black" if k == 50 else "white", mew=1.0, label=lab)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=2, frameon=False)
    fig.supxlabel("ESS(random-model split) / ESS(family-blocked split), log scale", fontsize=style.LABEL)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
