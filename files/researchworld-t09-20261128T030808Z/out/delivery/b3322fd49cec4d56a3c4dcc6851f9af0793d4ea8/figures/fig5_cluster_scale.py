"""Fig. 5 (claim: a falling d_eff helps; the right arm of the cluster-scale curve is a failure rate, not a smooth bend).

Scale suite (cluster design, p = 1/2, sigma = 1, REG-A) on ba, ws, sbm_sparse, sbm_dense; x = achieved number of
clusters K (distinct clusters of the row's cluster set, K_ach), drawn from many small clusters (left) to few large
ones (right).
(a) d_eff (cells.csv).  (b) normalised RMSE of REG-A, mean over the six mechanisms (cells.csv); an open marker means that
some mechanism had undefined draws at that scale (RMSE over the defined draws).  (c) share of replications in which the
fit is undefined (filled; results/rev9/scale_tail.csv, 'undef', pooled over mechanisms) and share with |error| > 0.5 or
undefined (open; 'P_gt0.5_fail'), with the identity 2^(1-K) (all clusters in one arm, scale_tail.csv 'all_one_arm').
Usage: python3 fig5_cluster_scale.py [--out fig5_cluster_scale.pdf]
"""
import argparse, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="fig5_cluster_scale.pdf")
ap.add_argument("--cells", default=None)
ap.add_argument("--tail", default=os.path.join(common.RESULTS, "rev9", "scale_tail.csv"))
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
tail = pd.read_csv(a.tail)

GR = [("ws", "WS", O["green"], "o"), ("ba", "BA", O["blue"], "s"), ("sbm_sparse", "SBM sparse", O["orange"], "^"), ("sbm_dense", "SBM dense", O["red"], "D")]
sc = common.select(c, suite="scale", method="REG-A", design="cluster", p=0.5, sigma=1)
g = sc.groupby(["graph", "cluster_set"]).agg(K=("K_ach", "first"), d_eff=("d_eff", "first"), nrmse=("nrmse", "mean"),
                                             und=("n_valid", lambda s: 0)).reset_index()
bad = sc.assign(u=sc.n_valid < sc.n_rep).groupby(["graph", "cluster_set"]).u.any().rename("any_und").reset_index()
g = g.merge(bad, on=["graph", "cluster_set"]).sort_values(["graph", "K"])
t = tail[tail.method == "REG-A"]

fig, axes = plt.subplots(1, 3, figsize=(style.FULL, 2.2), gridspec_kw={"wspace": 0.66, "width_ratios": [1, 1, 1.45]})
KT = [400, 100, 25, 6]
for ax in axes:
    ax.set_xscale("log"); ax.set_xlim(650, 3.6)
    ax.xaxis.set_major_locator(FixedLocator(KT)); ax.xaxis.set_major_formatter(FixedFormatter([str(k) for k in KT]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("clusters $K$ (coarser $\\rightarrow$)")
for gname, lab, col, mk in GR:
    s = g[g.graph == gname]
    axes[0].plot(s.K, s.d_eff, color=col, marker=mk, ms=3.5, lw=1.2, label=lab)
    axes[1].plot(s.K, s.nrmse, color=col, marker=mk, ms=3.5, lw=1.2)
    o = s[s.any_und]
    axes[1].plot(o.K, o.nrmse, ls="none", marker=mk, ms=3.5, mfc="white", mec=col)
    u = t[t.graph == gname].sort_values("K_ach")
    axes[2].plot(u.K_ach, u.undef, color=col, marker=mk, ms=3.5, lw=1.2)
    axes[2].plot(u.K_ach, u["P_gt0.5_fail"], color=col, marker=mk, ms=3.5, lw=0.8, ls=":", mfc="white")
kk = np.linspace(3.6, 14, 100)
axes[2].plot(kk, 2.0 ** (1 - kk), color="k", lw=1.0)
axes[2].set_ylim(-0.012, 0.16)
axes[0].set_yscale("log"); axes[0].set_ylabel("effective degree")
axes[0].yaxis.set_major_locator(FixedLocator([1, 2, 5, 10])); axes[0].yaxis.set_major_formatter(FixedFormatter(["1", "2", "5", "10"]))
axes[0].yaxis.set_minor_locator(NullLocator())
axes[1].set_ylabel("normalised RMSE")
axes[2].set_ylabel("share of replications")
for ax, tag, ttl in zip(axes, "abc", ["effective degree", "REG-A error", "failure rate"]):
    ax.set_title(f"({tag}) {ttl}", loc="left", fontsize=8)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=4, fontsize=7, handlelength=1.6, columnspacing=1.2)
from matplotlib.lines import Line2D
h2 = [Line2D([], [], color="0.3", lw=1.2, marker="o", ms=3.5, label="fit undefined"),
      Line2D([], [], color="0.3", lw=0.8, ls=":", marker="o", ms=3.5, mfc="white", label="$|$error$|>0.5$ or undefined"),
      Line2D([], [], color="k", lw=1.0, label="all clusters in one arm")]
axes[2].legend(handles=h2, loc="upper center", bbox_to_anchor=(-0.9, -0.3), ncol=3, fontsize=7, handlelength=1.8, columnspacing=1.2)
style.save(fig, a.out)
