"""F3: selector minus random on common targets vs k (primary family). Data: results/common_rnd20.csv, family == primary."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from style import setup, panel_label, FULL, SEL, PRED

RES, OUT = sys.argv[1], sys.argv[2]
d = pd.read_csv(f"{RES}/common_rnd20.csv")
d = d[d.family == "primary"]
assert len(d) == 56
KS = [1, 2, 3, 5, 8, 12, 20]
setup()
fig, axs = plt.subplots(1, 2, figsize=(FULL, 2.4), sharey=True, gridspec_kw=dict(wspace=0.08))
xs = np.arange(len(KS))
off = {"facility": -0.15, "kmedoids": -0.05, "pivqr": 0.05, "aopt": 0.15}
for ax, pred, lab in zip(axs, ["ridge", "knn"], "ab"):
    ax.axhline(0, color="black", lw=0.8, ls=(0, (1, 1)))
    for sel in ["facility", "kmedoids", "pivqr", "aopt"]:
        s = d[(d.selector == sel) & (d.predictor == pred)].set_index("k").loc[KS]
        sig = ((s.p_holm < 0.05) & ((s.ci_lo > 0) | (s.ci_hi < 0))).values
        st = SEL[sel]
        xx = xs + off[sel]
        ax.fill_between(xx, s.ci_lo, s.ci_hi, color=st["color"], alpha=0.15, lw=0)
        ax.plot(xx, s.diff_common_vs_random, color=st["color"], ls=st["ls"], lw=1.0, label=st["label"])
        ax.plot(xx[sig], s.diff_common_vs_random.values[sig], ls="", marker=st["marker"], color=st["color"], ms=4)
        ax.plot(xx[~sig], s.diff_common_vs_random.values[~sig], ls="", marker=st["marker"], mfc="white", mec=st["color"], mew=0.8, ms=4)
    ax.set_xticks(xs); ax.set_xticklabels(KS); ax.set_xlabel("revealed tasks $k$")
    ax.set_title(PRED[pred], loc="center", fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
axs[0].set_ylabel("RMSE vs random (z-scale)")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=4, handlelength=2.4, columnspacing=1.2, bbox_to_anchor=(0.54, 1.0))
axs[1].text(0.98, 0.97, "filled: Holm $p<0.05$, CI excludes 0\nopen: not detectable", transform=axs[1].transAxes,
            ha="right", va="top", fontsize=7.5)
axs[0].text(0.02, 0.97, "above 0: worse than random", transform=axs[0].transAxes, fontsize=7.5, color="#444444", va="top")
axs[0].text(0.02, 0.03, "below 0: better than random", transform=axs[0].transAxes, fontsize=7.5, color="#444444", va="bottom")
axs[0].set_ylim(-0.22, 0.26)
fig.subplots_adjust(left=0.09, right=0.99, bottom=0.17, top=0.83)
fig.savefig(OUT, bbox_inches=None)
