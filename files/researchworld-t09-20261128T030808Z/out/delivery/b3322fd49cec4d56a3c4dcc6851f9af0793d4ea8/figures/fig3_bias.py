"""Fig. 3 (claim: bias dominates, does not shrink with n, and saturates in the corner distance while SD keeps growing).

(a) measured bias of REG-A against the exact projection bias (bias_pred_exact, the noise-free design mean minus
    tau), all six mechanisms; every Bernoulli cell with sigma > 0 of the degree and main suites (small markers,
    1.96 MC SE bars on the measured bias) and the size suite (sbm_sparse at n = 500, 2000, 8000; large markers).
    The diagonal is the identity.
(b) p = 1/2 (Z0 = Z1 = Z), sigma = 1, REG-A, random-regular graphs (n = 2000, d = 5..80): |bias| of each curved
    mechanism and the SD of the estimate (linear mechanism; the other mechanisms are within a few percent except
    where noted in the caption) against Z.
Input: results/cells.csv. Usage: python3 fig3_bias.py [--out fig3_bias.pdf]
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="fig3_bias.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
MECH = ["linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium"]
CURVED = ["saturating", "sigmoid", "two_hop", "equilibrium"]
MK = dict(zip(MECH, ["o", "s", "^", "v", "D", "P"]))
MC = dict(zip(MECH, [O["black"], O["grey"], O["blue"], O["red"], O["green"], O["purple"]]))

fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.FULL, 2.55), gridspec_kw={"wspace": 0.3})

# (a)
base = common.select(c, method="REG-A", design="bernoulli", sigma=1)
base = base[base.bias_pred_exact.notna() & base.suite.isin(["degree", "main"])]
for m in MECH:
    s = base[base.mech == m]
    ax.errorbar(s.bias_pred_exact, s.bias, yerr=1.96 * s.bias_mcse, ls="none", marker=MK[m], ms=2.2, color=MC[m],
                alpha=0.55, elinewidth=0.4, mec="none")
size = common.select(c, method="REG-A", suite="size")
two = common.select(c, method="REG-A", graph="sbm_sparse", suite="main", p=0.5, gamma=1, sigma=1)
sz = []
for lab, src, mk, ms in [("$n{=}500$", size[size.n == 500], "<", 5.5), ("$n{=}2000$", two, "o", 5.0), ("$n{=}8000$", size[size.n == 8000], ">", 5.5)]:
    for m in CURVED:
        s = src[src.mech == m]
        ax.plot(s.bias_pred_exact, s.bias, ls="none", marker=mk, ms=ms, mfc="none", mec=MC[m], mew=0.8)
    sz.append(Line2D([], [], ls="none", marker=mk, ms=ms, mfc="none", mec="k", mew=1.0, label=lab))
lim = [-1.25, 1.6]
ax.plot(lim, lim, color="k", lw=0.7, zorder=0)
ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("exact projection bias"); ax.set_ylabel("measured bias of REG-A")
ax.set_title("(a) measured vs exact bias", loc="left", fontsize=8)
mech_h = [Line2D([], [], ls="none", marker=MK[m], ms=3.5, color=MC[m], label=m.replace("_", " ")) for m in MECH]
ax.legend(handles=mech_h + sz, loc="upper left", fontsize=7, ncol=1, handlelength=1.0, labelspacing=0.1, borderaxespad=0.1, columnspacing=0.8)

# (b)
g = common.select(c, suite="degree", method="REG-A", sigma=1, p=0.5, n=2000)
g = g[g.graph.str.startswith("rr_")]
CURVED = ["saturating", "sigmoid", "two_hop", "equilibrium"]
for m in CURVED:
    s = g[g.mech == m].sort_values("Z1")
    bx.errorbar(s.Z1, s.bias.abs(), yerr=1.96 * s.bias_mcse, color=MC[m], marker=MK[m], ms=4, lw=1.3, capsize=0,
                elinewidth=0.6, ls="-", label=m.replace("_", " "))
s = g[g.mech == "linear"].sort_values("Z1")
bx.errorbar(s.Z1, s.sd, yerr=1.96 * s.sd_mcse, color="k", marker="o", mfc="none", ms=4, lw=1.3, ls="--", capsize=0, elinewidth=0.6, label="SD")
bx.set_xscale("log"); bx.set_yscale("log")
XT = [2, 3, 4, 6, 9]
bx.xaxis.set_major_locator(FixedLocator(XT)); bx.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT]))
bx.xaxis.set_minor_locator(NullLocator())
bx.yaxis.set_major_locator(FixedLocator([0.1, 0.2, 0.5, 1])); bx.yaxis.set_major_formatter(FixedFormatter(["0.1", "0.2", "0.5", "1"]))
bx.yaxis.set_minor_locator(NullLocator())
bx.set_xlabel("corner distance $Z$ ($p{=}0.5$)"); bx.set_ylabel("|bias| (solid), SD (dashed)")
bx.set_title("(b) bias saturates, SD grows", loc="left", fontsize=8)
bx.set_ylim(0.06, 7)
bx.legend(loc="upper left", fontsize=7, ncol=2, handlelength=1.5, labelspacing=0.15, columnspacing=0.7, borderaxespad=0.1)
style.save(fig, a.out)
