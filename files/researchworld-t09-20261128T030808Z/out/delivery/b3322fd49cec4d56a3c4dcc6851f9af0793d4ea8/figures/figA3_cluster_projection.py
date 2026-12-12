"""Appendix Fig. A3: does the corner-distance collapse carry over to cluster randomisation?

Projection-cluster suite (sigma = 0, p = 1/2, gamma = 1, REG-A): |projection bias| against the corner distance Z of the
cluster design (Z1 = sqrt(d_eff (1-p)/p), d_eff measured on the cluster assignment, so K_ach clusters give d_eff = 2 or less when
K is small). One line per graph through its cluster sets (s5 ... s500, plus the base clustering), labelled by the number of
clusters K at its ends. Grey points: the Bernoulli projection suite on the flat-degree graphs (rr, ER), the curve of Fig. 3b / A1.
Input: results/cells.csv (suites projection, projection_cluster). Usage: python3 figA3_cluster_projection.py
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA3_cluster_projection.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
cl = common.select(c, suite="projection_cluster", method="REG-A", p=0.5, gamma=1.0, sigma=0, graph=["ba", "sbm_dense", "sbm_sparse", "ws"])
bn = common.select(c, suite="projection", method="REG-A", design="bernoulli", p=0.5, gamma=1.0, sigma=0)
bn = bn[bn.graph.str.startswith(("rr_", "er_"))]
G = [("ws", O["green"], "D", "WS"), ("ba", O["blue"], "^", "BA"), ("sbm_sparse", O["sky"], "s", "SBM sparse"), ("sbm_dense", O["red"], "o", "SBM dense")]
fig, axes = plt.subplots(1, 2, figsize=(style.FULL, 2.7), gridspec_kw={"wspace": 0.28})
for ax, mech, ylim, yt in [(axes[0], "sigmoid", (0.01, 1.8), [0.03, 0.1, 0.3, 1]), (axes[1], "saturating", (0.008, 0.3), [0.01, 0.02, 0.05, 0.1, 0.2])]:
    b = bn[bn.mech == mech]
    ax.plot(b.Z1, b.bias.abs(), ls="none", marker="o", ms=3.0, color="0.65", mec="0.35", mew=0.3, label="Bernoulli, rr/ER")
    for g, col, mk, lab in G:
        t = cl[(cl.graph == g) & (cl.mech == mech)].sort_values("K_ach")
        ax.plot(t.Z1, t.bias.abs(), ls="-", lw=0.9, marker=mk, ms=4.5, color=col, mec="k", mew=0.3, label=lab + " (cluster)")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(*ylim)
    XT = [1, 1.5, 2, 3]
    ax.xaxis.set_major_locator(FixedLocator(XT)); ax.xaxis.set_major_formatter(FixedFormatter(["1", "1.5", "2", "3"]))
    ax.xaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_locator(FixedLocator(yt)); ax.yaxis.set_major_formatter(FixedFormatter([f"{v:g}" for v in yt]))
    ax.set_xlabel("corner distance $Z$ of the design")
    ax.set_title(f"({'ab'[axes.tolist().index(ax)]}) {mech}", loc="left", fontsize=8)
axes[0].set_ylabel("|projection bias|")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=5, fontsize=7, handlelength=1.4, columnspacing=0.8, handletextpad=0.3)
style.save(fig, a.out)
