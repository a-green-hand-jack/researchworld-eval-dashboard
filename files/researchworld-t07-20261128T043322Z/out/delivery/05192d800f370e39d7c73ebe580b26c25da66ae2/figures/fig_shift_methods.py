"""Fig. 3 (C2): purely predictive bundles vs the random subset mean under iid / frontier / family holdout.

Input: results/primary.csv (random-effects pooled RMSE ratio over benchmarks, 95% family-clustered bootstrap CI;
ratio 1 = random subset mean). One panel per primary budget; within a panel, regimes on x and one marker per bundle
(selection|estimator). The design-based diff-src estimator is drawn as the reference bundle.
Bundles are a figure-level choice (listed in BUNDLES); published-method names are used only if results/methods.csv maps them.
usage: python3 figures/fig_shift_methods.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("primary.csv", rdir)
style.apply()
BUNDLES = [("neyman", "diff_src"), ("srs", "pred_lr"), ("srs", "ridge"), ("srs", "knn"),
           ("srs", "assessor"), ("srs", "gpirt_lr"), ("anchor_det", "anchor_w")]
REGIMES = ["iid", "frontier", "family"]
NS = (50, 200)
fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH_IN, 2.5), sharey=True)
nb = len(BUNDLES)
sub = df[df.n.isin(NS) & df.regime.isin(REGIMES) & df.apply(lambda r: (r.selection, r.estimator) in BUNDLES, axis=1)]
YLIM = (max(0.3, min(0.7, sub.lo.min() / 1.1)), 4.0)   # lower limit from the data; upper bars beyond 4 are clipped with an arrow
for ax, n in zip(axes, NS):
    ax.axhline(1.0, color=style.REF_COLOR, lw=0.9, zorder=1)
    ax.axhline(1.05, color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), zorder=1)
    for i, (sel, est) in enumerate(BUNDLES):
        st = style.METHOD[est]
        for r, regime in enumerate(REGIMES):
            g = df[(df.regime == regime) & (df.n == n) & (df.selection == sel) & (df.estimator == est)]
            if g.empty:
                continue
            g = g.iloc[0]
            x = r + (i - (nb - 1) / 2) * 0.1
            ax.errorbar([x], [g.pooled_ratio], yerr=[[g.pooled_ratio - g.lo], [g.hi - g.pooled_ratio]], fmt=st["marker"],
                        color=st["color"], ms=4.5, elinewidth=0.9, capsize=1.5, zorder=3)
            if g.hi > YLIM[1]:
                ax.annotate("", xy=(x, YLIM[1]), xytext=(x, YLIM[1] * 0.85), arrowprops=dict(arrowstyle="->", color=st["color"], lw=0.8))
    ax.set_yscale("log"); ax.set_ylim(*YLIM)
    ax.set_xlim(-0.55, len(REGIMES) - 0.45)
    ax.set_xticks(range(len(REGIMES))); ax.set_xticklabels([style.REGIME_TITLE[r].replace(" ", "\n") for r in REGIMES])
    ax.grid(axis="x", visible=False)
    tk = [t for t in (0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 3.0) if YLIM[0] <= t <= YLIM[1]]
    ax.set_yticks(tk); ax.set_yticklabels([f"{t:g}" for t in tk])
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_title(f"$n={n}$ items", pad=3)
axes[0].set_ylabel("RMSE ratio to random mean")
h = [Line2D([], [], color=style.METHOD[e]["color"], marker=style.METHOD[e]["marker"], ls="", ms=4.5,
            label=f"{style.METHOD[e]['label']} [{s}]") for s, e in BUNDLES]
style.legend_below(fig, h, 2, 1.2, 0.3)
fig.subplots_adjust(left=0.09, right=0.995, top=0.92, bottom=0.12, wspace=0.05)
style.save(fig, os.path.join(out, "fig_shift_methods.pdf"))
