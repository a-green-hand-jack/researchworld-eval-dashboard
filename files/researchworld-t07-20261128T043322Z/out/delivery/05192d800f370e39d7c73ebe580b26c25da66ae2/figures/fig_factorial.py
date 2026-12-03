"""Fig. 5 (C4): selection x estimator factorial, RMSE ratio to the random subset mean.

Input: results/primary.csv (random-effects pooled ratio over the benchmarks that have the cell). One file per
(regime, n): fig_factorial_<regime>_n<n>.pdf. Rows = item-selection design, columns = estimator; blank = cell not run
(deterministic selectors have no design-based estimators). Bold = 95% CI excludes 1. Colour is centred at 1 on a log scale
(blue < 1: better than random mean; orange > 1: worse); the numbers carry the values, so the figure reads in grey scale.
usage: python3 figures/fig_factorial.py [RESULTS_DIR] [OUT_DIR] [n ...]
"""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
NS = [int(x) for x in sys.argv[3:]] or [50, 200]
df = load.read("primary.csv", rdir)
style.apply()
ROWS = [("srs", "random"), ("neyman", "Neyman"), ("strat", "stratified"), ("anchor", "anchor-style (random)"), ("info", "info (random)"),
        ("anchor_det", "anchor-style (fixed)"), ("info_det", "info (fixed)")]
COLS = [("mean", "mean"), ("ht", "HT"), ("hajek", "Hajek"), ("poststrat", "post-strat."), ("reg_src", "GREG src"),
        ("diff_src", "diff-src"), ("diff_lr", "diff-LR"), ("dsplit_lr", "split-LR"), ("pred_lr", "pred-LR"),
        ("pirt_lr", "p-IRT-style"), ("gpirt_lr", "gp-IRT-style"), ("ridge", "ridge")]
cmap = LinearSegmentedColormap.from_list("bw_or", [style.OKABE["blue"], "#ffffff", style.OKABE["orange"]])
norm = TwoSlopeNorm(vcenter=0.0, vmin=-0.45, vmax=0.45)   # on log10 ratio, symmetric
for n in NS:
    for regime in ("iid", "frontier", "family"):
        g = df[(df.regime == regime) & (df.n == n)]
        if g.empty:
            continue
        fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH_IN, 2.45))
        ax.grid(False)
        for i, (sel, sl) in enumerate(ROWS):
            for j, (est, el) in enumerate(COLS):
                c = g[(g.selection == sel) & (g.estimator == est)]
                if c.empty:
                    ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fc="white", ec="#e5e5e5", lw=0.5))
                    continue
                r = c.iloc[0]
                v = np.log10(r.pooled_ratio)
                col = cmap(norm(np.clip(v, -0.45, 0.45)))
                ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fc=col, ec="white", lw=0.8))
                lum = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]
                bold = (r.hi < 1) or (r.lo > 1)
                ax.text(j, i, f"{r.pooled_ratio:.2f}" if r.pooled_ratio < 10 else ">10", ha="center", va="center", fontsize=style.MIN_PT,
                        color="white" if lum < 0.45 else "black", fontweight="bold" if bold else "normal")
        ax.set_xlim(-.5, len(COLS) - .5); ax.set_ylim(len(ROWS) - .5, -.5)
        ax.set_xticks(range(len(COLS))); ax.set_xticklabels([c[1] for c in COLS], rotation=40, ha="right", rotation_mode="anchor")
        ax.set_yticks(range(len(ROWS))); ax.set_yticklabels([r[1] for r in ROWS])
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(f"{style.REGIME_TITLE[regime]}, $n={n}$ (estimator in columns, item selection in rows)", pad=4, loc="left", x=-0.19)   # starts at the figure edge
        fig.subplots_adjust(left=0.235, right=0.995, top=0.9, bottom=0.2)
        style.save(fig, os.path.join(out, f"fig_factorial_{regime}_n{n}.pdf"))
        plt.close(fig)
