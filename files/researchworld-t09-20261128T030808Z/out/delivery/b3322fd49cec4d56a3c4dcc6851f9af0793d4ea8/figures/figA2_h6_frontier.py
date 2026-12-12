"""Appendix Fig. A2: the width-coverage frontier of the spread-based intervals (H6, H6b) and the negative H6c.

One faint point per cell (graph x mechanism x p; 300 cells per interval): half-width as a multiple of the HC1 half-width of
the same cell (log x) against coverage (y). Large markers are the medians over cells; the dotted line is the 0.93 'holds' bar.
Input: results/rev9/h6_cells.csv. Usage: python3 figA2_h6_frontier.py [--out figA2_h6_frontier.pdf]
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA2_h6_frontier.pdf")
ap.add_argument("--h6", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
h = pd.read_csv(a.h6 or common.RESULTS + "/rev9/h6_cells.csv")
S = [("HC1", O["black"], "o", "HC1"), ("H6c", O["green"], "v", "H6c"), ("H6", O["blue"], "s", "H6"), ("H6b", O["red"], "D", "H6b")]
fig, ax = plt.subplots(figsize=(style.FULL, 2.7))
ax.axhline(0.93, color="0.4", ls=":", lw=0.8)
ax.text(0.97, 0.93, "0.93", transform=ax.get_yaxis_transform(), ha="right", va="bottom", fontsize=7, color="0.3")
for name, col, mk, lab in S:
    t = h[h.interval == name]
    ax.plot(t.halfwidth_ratio_hc1, t.coverage, ls="none", marker=mk, ms=2.5, color=col, alpha=0.18, mew=0)
for name, col, mk, lab in S:
    t = h[h.interval == name]
    n_hold = int(t.holds.sum())
    ax.plot(t.halfwidth_ratio_hc1.median(), t.coverage.median(), ls="none", marker=mk, ms=8, color=col, mec="k", mew=0.8,
            label=f"{lab}: median {t.halfwidth_ratio_hc1.median():.2f}x wide, {n_hold}/{len(t)} cells hold")
ax.set_xscale("log")
XT = [1, 2, 5, 10, 30, 100]
ax.xaxis.set_major_locator(FixedLocator(XT)); ax.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT]))
ax.xaxis.set_minor_locator(NullLocator())
ax.set_xlabel("half-width / HC1 half-width, same cell")
ax.set_ylabel("coverage of the 95% interval")
ax.set_ylim(-0.03, 1.04)
ax.legend(loc="lower right", fontsize=7, framealpha=0.95, handletextpad=0.3, borderpad=0.4)
style.save(fig, a.out)
