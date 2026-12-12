"""Fig. 9 (appendix, C1 detail): per-benchmark RMSE ratio to the random subset mean, Neyman design, one panel per regime.

Input: results/cell_summary.csv (10_aggregate.py, param == ALL): rmse_ratio with its 95% clustered-bootstrap interval, per benchmark.
Rows are benchmarks (Open LLM Leaderboard, then HELM); two estimators of the design-based family dodged vertically; n = 50 filled, n = 200 open.
Benchmarks without the cell are left blank. 1.0 = random subset mean.
usage: python3 figures/fig_perbench.py [RESULTS_DIR] [OUT_DIR]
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
cs = load.read("cell_summary.csv", rdir)
cs = cs[(cs.regime_param == "ALL") & (cs.selection == "neyman") & cs.n.isin([50, 200])]
style.apply()
regimes = [r for r in ("iid", "frontier", "family") if r in set(cs.regime)]
benches = [b for b in style.BENCH_ORDER if b in set(cs.bench)]
ESTS = ["diff_src", "diff_lr"]
fig, axes = plt.subplots(1, len(regimes), figsize=(style.TEXT_WIDTH_IN, 0.21 * len(benches) + 1.35), sharey=True)
axes = np.atleast_1d(axes)
y0 = {b: i for i, b in enumerate(benches)}
offs = {("diff_src", 50): -0.27, ("diff_src", 200): -0.09, ("diff_lr", 50): 0.09, ("diff_lr", 200): 0.27}
for ax, r in zip(axes, regimes):
    ax.axvline(1.0, color=style.REF_COLOR, lw=0.9, zorder=1)
    for e in ESTS:
        st = style.METHOD[e]
        for n in (50, 200):
            g = cs[(cs.regime == r) & (cs.estimator == e) & (cs.n == n)]
            g = g[g.bench.isin(y0)]
            y = np.array([y0[b] + offs[(e, n)] for b in g.bench])
            ax.errorbar(g.rmse_ratio, y, xerr=[g.rmse_ratio - g.rmse_ratio_lo, g.rmse_ratio_hi - g.rmse_ratio], fmt="none",
                        ecolor=st["color"], elinewidth=0.7, zorder=2)
            ax.scatter(g.rmse_ratio, y, s=14, marker=st["marker"], color=st["color"], facecolor=st["color"] if n == 50 else "white",
                       linewidths=0.8, zorder=3)
    ax.set_title(style.REGIME_TITLE[r], pad=3); ax.set_xlabel("RMSE ratio")
    ax.set_xscale("log")
    ticks = [0.7, 0.85, 1.0]
    ax.set_xticks(ticks); ax.set_xticklabels([f"{t:g}" for t in ticks]); ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(axis="y", visible=False)
axes[0].set_yticks(range(len(benches))); axes[0].set_yticklabels([style.BENCH_LABEL[b] for b in benches]); axes[0].set_ylim(len(benches) - 0.4, -0.6)
h = [Line2D([], [], color=style.METHOD[e]["color"], marker=style.METHOD[e]["marker"], ls="", ms=4.5, label=style.METHOD[e]["label"] + " [Neyman]") for e in ESTS]
h += [Line2D([], [], color="k", marker="o", mfc="k", ls="", ms=4.5, label="$n=50$"), Line2D([], [], color="k", marker="o", mfc="w", ls="", ms=4.5, label="$n=200$")]
style.legend_below(fig, h, 2, 1.2, 0.5)
fig.subplots_adjust(left=0.2, right=0.995, top=0.94, bottom=0.12 if len(benches) > 8 else 0.2, wspace=0.16)
style.save(fig, os.path.join(out, "fig_perbench.pdf"))
print("wrote fig_perbench.pdf")
