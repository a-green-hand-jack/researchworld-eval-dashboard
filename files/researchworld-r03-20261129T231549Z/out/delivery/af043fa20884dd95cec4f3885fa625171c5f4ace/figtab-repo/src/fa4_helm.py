"""FA4 (appendix): HELM Lite (90 models x 10 scenarios), ridge, common targets. (a) RMSE against k with the mean-predictor and floor
lines; (b) selector minus random with paired 95% bootstrap CIs. k = 7 is the full pool, where every selector coincides.
Data: results/helm_all_curve.csv, helm_diff.csv."""
import sys
import matplotlib.pyplot as plt
import pandas as pd
from style import setup, panel_label, FULL, SEL

RES, OUT = sys.argv[1], sys.argv[2]
c = pd.read_csv(f"{RES}/helm_all_curve.csv")
d = pd.read_csv(f"{RES}/helm_diff.csv")
mean = c[(c.selector == "none")].iloc[0]
floor = c[c.selector == "floor"].iloc[0]
sty = dict(SEL)
sty["S1"] = dict(color="#E69F00", marker="o", ls="-", label="Bayesian greedy")
ORDER = ["random", "facility", "kmedoids", "pivqr", "aopt", "S1"]
setup()
fig, axs = plt.subplots(1, 2, figsize=(FULL, 2.9), gridspec_kw=dict(wspace=0.28))
ax = axs[0]
ax.axhline(mean.rmse, color="#555555", lw=0.8, ls=(0, (4, 2)))
ax.axhspan(floor.ci_lo, floor.ci_hi, color="#999999", alpha=0.25, lw=0)
ax.axhline(floor.rmse, color="#555555", lw=0.8)
for sel in ORDER:
    s = c[(c.selector == sel) & (c.predictor == "ridge") & (c.k >= 1)].sort_values("k")
    st = sty[sel]
    s = s[s.k < 7]
    if sel == "random":
        ax.fill_between(s.k, s.ci_lo, s.ci_hi, color=st["color"], alpha=0.13, lw=0)
    ax.plot(s.k, s.rmse, color=st["color"], ls=st["ls"], marker=st["marker"], ms=3.2, lw=1.0, label=st["label"])
full = c[(c.selector == "random") & (c.predictor == "ridge") & (c.k == 7)].iloc[0]
ax.plot([7], [full.rmse], marker="o", ms=4.5, mfc="white", mec="black", mew=1.0, ls="none", zorder=5)
ax.annotate("full pool:\nall selectors equal", (7, full.rmse), xytext=(-4, 20), textcoords="offset points", ha="right", va="bottom",
            fontsize=7.2, color="#444444", arrowprops=dict(arrowstyle="-", lw=0.5, color="#888888"))
ax.text(0.7, mean.rmse + 0.012, "mean predictor ($k=0$)", ha="left", va="bottom", fontsize=7.2, color="#444444")
ax.text(0.7, floor.ci_lo - 0.012, "floor", ha="left", va="top", fontsize=7.2, color="#444444")
ax.set_xticks(range(1, 8)); ax.set_xlim(0.6, 7.4); ax.set_ylim(0.3, 0.95)
ax.set_xlabel("revealed tasks $k$"); ax.set_ylabel("RMSE on common targets (z-scale)")
panel_label(ax, "(a)")
ax = axs[1]
ax.axhline(0, color="#333333", lw=0.7)
SEL_B = ["facility", "kmedoids", "pivqr", "aopt", "S1"]
w = 0.7
for i, sel in enumerate(SEL_B):
    s = d[(d.design == "common") & (d.comparison == "minus random") & (d.selector == sel) & (d.predictor == "ridge")].sort_values("k")
    assert list(s.k) == [1, 2, 3, 4, 5, 6]
    st = sty[sel]
    x = s.k + (i - (len(SEL_B) - 1) / 2) * w / len(SEL_B)
    ax.vlines(x, s.ci_lo, s.ci_hi, color=st["color"], lw=1.0)
    ax.plot(x, s.mean_diff, ls="none", marker=st["marker"], ms=3.4, color=st["color"], mfc=st["color"], label=st["label"])
ax.set_xticks(range(1, 7)); ax.set_xlim(0.45, 6.55)
ax.set_xlabel("revealed tasks $k$"); ax.set_ylabel("RMSE minus random")
panel_label(ax, "(b)")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=6, handlelength=1.8, columnspacing=0.9, handletextpad=0.4, bbox_to_anchor=(0.52, 1.0))
fig.subplots_adjust(left=0.095, right=0.995, bottom=0.17, top=0.85)
fig.savefig(OUT, bbox_inches=None)
