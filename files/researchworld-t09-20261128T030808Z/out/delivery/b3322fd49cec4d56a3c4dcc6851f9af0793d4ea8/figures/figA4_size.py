"""Appendix Fig. A4: the size sweep. Bias does not depend on n; the SD falls as n^(-1/2).

REG-A on sbm_sparse at n = 500, 2000, 8000 (p = 1/2, sigma = 1, gamma = 1, Bernoulli design). n = 500 and 8000 come from the size
suite, n = 2000 from the main suite. Left: |bias| (log), right: SD (log) with an n^(-1/2) line through the n = 2000 point of the linear mechanism.
Input: results/cells.csv. Usage: python3 figA4_size.py
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA4_size.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
sz = common.select(c, suite="size", method="REG-A", p=0.5, gamma=1.0, sigma=1)
mn = common.select(c, suite="main", method="REG-A", graph="sbm_sparse", design="bernoulli", p=0.5, gamma=1.0, sigma=1)
d = __import__("pandas").concat([sz, mn])
# marker and colour of each mechanism as in Fig. 3
MECH = [("linear", O["black"], "o", "-"), ("interaction", O["grey"], "s", "--"), ("saturating", O["blue"], "^", "-."),
        ("sigmoid", O["red"], "v", "-"), ("two_hop", O["green"], "D", ":"), ("equilibrium", O["purple"], "P", "--")]
fig, axes = plt.subplots(1, 2, figsize=(style.FULL, 2.6), gridspec_kw={"wspace": 0.3})
NT = [500, 2000, 8000]
for name, col, mk, ls in MECH:
    t = d[d.mech == name].sort_values("n")
    assert list(t.n) == NT, (name, list(t.n))
    if name not in ("linear", "interaction"):
        axes[0].plot(t.n, t.bias.abs(), ls=ls, marker=mk, ms=4.5, color=col, mec="k", mew=0.3, lw=0.9, label=name)
    axes[1].plot(t.n, t.sd, ls=ls, marker=mk, ms=4.5, color=col, mec="k", mew=0.3, lw=0.9, label=name)
ref = d[(d.mech == "linear") & (d.n == 2000)].sd.iloc[0]
x = np.array(NT)
axes[1].plot(x, ref * np.sqrt(2000 / x) * 0.8, color="0.3", lw=0.8, ls=(0, (1, 1.5)), zorder=5)
axes[1].text(500, ref * np.sqrt(2000 / 500) * 0.8 * 0.93, "$1/\\sqrt{n}$", ha="left", va="top", fontsize=7, color="0.2")
for ax, yl, yt in [(axes[0], "|bias| of REG-A", [0.05, 0.1, 0.2, 0.4, 0.8]), (axes[1], "SD of REG-A", [0.1, 0.2, 0.4])]:
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.xaxis.set_major_locator(FixedLocator(NT)); ax.xaxis.set_major_formatter(FixedFormatter(["500", "2000", "8000"]))
    ax.xaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_locator(NullLocator())
    if yt:
        ax.yaxis.set_major_locator(FixedLocator(yt)); ax.yaxis.set_major_formatter(FixedFormatter([f"{v:g}" for v in yt]))
    ax.set_xlabel("number of units $n$"); ax.set_ylabel(yl)
axes[0].set_title("(a) bias", loc="left", fontsize=8)
axes[1].set_title("(b) standard deviation", loc="left", fontsize=8)
h, l = axes[1].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=6, fontsize=7, handlelength=1.8, columnspacing=0.8, handletextpad=0.3)
style.save(fig, a.out)
