"""Fig. 8 (appendix, C7, exploratory): a-priori diagnostic vs realised gain.

Input: results/diagnostic.csv (21_diagnostic_summary.py: one row per benchmark x regime x split set (iid ALL, frontier top-k, family) x n in {50, 200},
the a-priori diagnostics vr_iid, vr_matched, src_acc_sd from the source models only, and the realised RMSE ratio of srs|diff_lr to srs|mean).
One point per such cell. x: (a) shift-matched diagnostic, (b) iid diagnostic, (c) source accuracy spread
(the baseline predictor of gain). No correlation is computed here: the statistics are in tab_diagnostic.tex (results/diagnostic_corr.csv).
usage: python3 figures/fig_diagnostic.py [RESULTS_DIR] [OUT_DIR]
"""
import glob, os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
d = load.read("diagnostic.csv", rdir).rename(columns={"vr_matched": "vr_matched", "src_acc_sd": "sd", "realised_ratio": "rmse_ratio"})
style.apply()
fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH_IN, 2.3))
MK = {50: "o", 200: "s"}
for ax, col, title, xl in ((axes[0], "vr_matched", "(a) shift-matched diagnostic", "diagnostic ratio"),
                           (axes[1], "vr_iid", "(b) iid diagnostic", "diagnostic ratio"),
                           (axes[2], "sd", "(c) source spread", "sd of source accuracy")):
    for r in ("family", "frontier", "iid"):   # iid cells (one per benchmark) drawn last so they stay visible
        for n in (50, 200):
            g = d[(d.regime == r) & (d.n == n)]
            c = style.REGIME_COLOR[r]
            ax.scatter(g[col], g.rmse_ratio, s=20, marker=MK[n], color=c, facecolor=c if n == 50 else "white", linewidths=0.9, zorder=3)
    if col != "sd":
        lo = min(d[col].min(), d.rmse_ratio.min()) - 0.02; hi = max(d[col].max(), d.rmse_ratio.max()) + 0.02
        ax.plot([lo, hi], [lo, hi], color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)), zorder=1)
        ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect("equal", adjustable="box")
    ax.set_title(title, pad=3, loc="left", fontsize=style.MIN_PT); ax.set_xlabel(xl)
axes[0].set_ylabel("realised RMSE ratio")
h = [Line2D([], [], color=style.REGIME_COLOR[r], marker="o", ls="", ms=5, label=style.REGIME_TITLE[r]) for r in ("iid", "frontier", "family")]
h += [Line2D([], [], color="k", marker="o", mfc="k", ls="", ms=5, label="$n=50$"), Line2D([], [], color="k", marker="s", mfc="w", ls="", ms=5, label="$n=200$"),
      Line2D([], [], color=style.REF_COLOR, lw=0.8, ls=(0, (4, 2)), label="diagnostic = realised")]
style.legend_below(fig, h, 3, 1.2, 0.5)
fig.subplots_adjust(left=0.08, right=0.995, top=0.9, bottom=0.2, wspace=0.4)
style.save(fig, os.path.join(out, "fig_diagnostic.pdf"))
print("wrote fig_diagnostic.pdf")
