"""F2: RMSE on the 40 common targets vs k, all selectors on one target set, with the global-mean line, the empirical floor
and the k reaching 50% and 75% of the gap. Data: results/common_all_curve.csv, common_all_kfrac.csv."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from style import setup, panel_label, FULL, SEL, PRED

RES, OUT = sys.argv[1], sys.argv[2]
c = pd.read_csv(f"{RES}/common_all_curve.csv")
kf = pd.read_csv(f"{RES}/common_all_kfrac.csv")
mean = c[(c.predictor == "mean") & (c.k == 0)].iloc[0]
floor = c[c.selector == "floor"].iloc[0]
assert floor.k == 187 and (c[c.selector == "random"].k.max() == 80)
gap = mean.rmse - floor.rmse
setup()
fig, axs = plt.subplots(1, 2, figsize=(FULL, 2.6), sharey=True, gridspec_kw=dict(wspace=0.08))
BANDS = ("random", "facility")      # bands only where gap marks are drawn; the others would overlap into one smear
for ax, pred, lab in zip(axs, ["ridge", "knn"], "ab"):
    ax.axhline(mean.rmse, color="#555555", lw=0.8, ls=(0, (4, 2)))
    ax.axhspan(floor.ci_lo, floor.ci_hi, color="#999999", alpha=0.25, lw=0)
    ax.axhline(floor.rmse, color="#555555", lw=0.8)
    for sel in ["random", "pivqr", "aopt", "facility"]:
        s = c[(c.selector == sel) & (c.predictor == pred) & (c.k >= 1)].sort_values("k")
        st = SEL[sel]
        if sel in BANDS:
            ax.fill_between(s.k, s.ci_lo, s.ci_hi, color=st["color"], alpha=0.13, lw=0)
        ax.plot(s.k, s.rmse, color=st["color"], ls=st["ls"], lw=1.0, label=st["label"])
    for frac in (0.5, 0.75):
        lev = mean.rmse - frac * gap
        ax.axhline(lev, color="#888888", lw=0.5, ls=(0, (1, 2)), zorder=1)
        ax.text(88, lev + 0.006, f"{int(frac*100)}% of gap", ha="right", va="bottom", fontsize=7.5, color="#444444")
    for sel in BANDS:
        s = c[(c.selector == sel) & (c.predictor == pred)].set_index("k")
        st = SEL[sel]
        for frac, dy in [(0.5, 0), (0.75, 0)]:
            k = int(kf[(kf.selector == sel) & (kf.predictor == pred) & (kf.fraction == frac)].k_first.iloc[0])
            y = s.loc[k, "rmse"]
            ax.plot([k], [y], marker=st["marker"], ms=5, mfc="white", mec=st["color"], mew=1.0, zorder=5)
            ax.annotate(f"{k}", (k, y), xytext=(7, -7) if sel == "random" else (-7, 7), textcoords="offset points",
                        ha="center", va="center", fontsize=7.5, color=st["color"], zorder=6,
                        bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.85))
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50]); ax.set_xticklabels([1, 2, 5, 10, 20, 50])
    ax.set_xlim(0.7, 90); ax.set_ylim(0.3, 1.0)
    ax.set_xlabel("revealed tasks $k$")
    ax.set_title(PRED[pred], loc="center", fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
    ax.text(88, mean.rmse + 0.008, "mean predictor ($k=0$)", ha="right", va="bottom", fontsize=7.5, color="#444444")
    ax.text(0.75, floor.ci_hi + 0.006, "floor ($k=187$)", ha="left", va="bottom", fontsize=7.5, color="#444444")
axs[0].set_ylabel("RMSE on common targets (z-scale)")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=4, handlelength=2.6, columnspacing=1.2, bbox_to_anchor=(0.54, 1.0))
fig.subplots_adjust(left=0.09, right=0.99, bottom=0.17, top=0.86)
fig.savefig(OUT, bbox_inches=None)
