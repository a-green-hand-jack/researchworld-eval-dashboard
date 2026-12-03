"""F4: ESS ratio of SADE (top) and Best-k from sources (bottom) against k, one line per number of sources S, per group.

Family-blocked split (interp). Group rows as delivered (geometric mean over benchmarks, log-scale
family-bootstrap CI). S = 100 exists only where the split leaves that many sources; absent S are not drawn.
Best-k is exploratory (dagger). Dashed grey: SRS + calibration at S = all, the simple source-history baseline.
"""
import matplotlib.pyplot as plt
import numpy as np
import style
from common import *

S_ORDER = ["10", "30", "100", "all"]
S_SHADE = {"10": 0.35, "30": 0.55, "100": 0.78, "all": 1.0}


def shade(color, f):
    import matplotlib.colors as mc
    c = np.array(mc.to_rgb(color))
    return tuple(1 - f * (1 - c))


ROWS = [("SADE", "SADE ESS ratio"), ("BESTK", "Best-$k$† ESS ratio")]


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    import matplotlib.ticker as mt
    df = cell(load(a.results, "cells", a.pilot), level="group", metric="ESS_RATIO", split="interp")
    groups = [g for g in GROUPS if g in set(df["group"])]
    fig, axes = plt.subplots(len(ROWS), len(groups), figsize=(style.TEXT_WIDTH, 3.15),
                             sharex=True, sharey=True, squeeze=False)
    for i, (m, ylab) in enumerate(ROWS):
        for ax, g in zip(axes[i], groups):
            d = df[df["group"] == g]
            for S in S_ORDER:
                r = cell(d, method=m, S=S).sort_values("k")
                if r.empty:
                    continue
                c = shade(GROUP_COLOR[g], S_SHADE[S])
                ax.fill_between(r["k"], r["ci_lo"], r["ci_hi"], color=c, alpha=0.18, lw=0)
                ax.plot(r["k"], r["value"], "-o", color=c, ms=3, label=f"S={S}")
            r = cell(d, method="SRS_CAL_ISO", S="all").sort_values("k")
            ax.plot(r["k"], r["value"], "--", color="#555555", lw=1, label="SRS + calib., S=all")
            ax.axhline(1.0, color="black", lw=0.8)
            ax.axhline(1.25, color="black", lw=0.8, ls=(0, (3, 2)))
            ax.set_xscale("log"); ax.set_yscale("log")
            ks = sorted(d["k"].unique())
            ax.set_xticks(ks, [str(k) for k in ks])
            ax.minorticks_off()
            if i == 0:
                ax.set_title(f"{GROUPS[g].replace(' (not pooled)', '')}", loc="left", fontsize=style.LABEL)
            if i == len(ROWS) - 1:
                ax.set_xlabel("$k$")
        axes[i, 0].set_ylabel(ylab)
    ax0 = axes[0, 0]
    ax0.set_yticks([0.25, 1, 4, 16])
    ax0.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax0.yaxis.set_minor_formatter(mt.NullFormatter())
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=len(l), frameon=False, handletextpad=0.3, columnspacing=1.0)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
