"""Fig. 2 (claim: the leverage formula gives the iid variance; HC standard errors understate the design variance).

(a) degree suite, random-regular graphs (n = 2000), p = 1/2, sigma = 1, REG-A: SD of the estimate over
    replications (1.96 MC SE bars) against pred_sd_iid, the exact leverage prediction, for all six mechanisms.
(b) sigma = 0, the four mechanisms whose design variance is not zero, six main graphs: root-mean-square standard
    error of each estimator divided by sd_design0 (the SD over designs of the noise-free estimate), against mean
    degree. HC1, HAC and model-based from the variance suite, block bootstrap from the robust suite (gamma = 1,
    Bernoulli design). Small markers are graph x mechanism cells; the thick line is the median over mechanisms
    and graphs within a degree group (the six graphs have d ~ 10, 44-50, 98).
Input: results/cells.csv. Usage: python3 fig2_variance.py [--out fig2_variance.pdf]
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="fig2_variance.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)

MECH = ["linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium"]
MK = dict(zip(MECH, ["o", "s", "^", "v", "D", "P"]))
MC = dict(zip(MECH, [O["black"], O["grey"], O["blue"], O["red"], O["green"], O["purple"]]))

fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.FULL, 2.45), gridspec_kw={"wspace": 0.33})

# (a)
g = common.select(c, suite="degree", method="REG-A", sigma=1, p=0.5, n=2000)
g = g[g.graph.str.startswith("rr_")]
pred = g.drop_duplicates("d_mean").sort_values("d_mean")
ax.plot(pred.d_mean, pred.pred_sd_iid, color="k", lw=1.0, zorder=1, label="leverage formula")
for i, m in enumerate(MECH):
    s = g[g.mech == m].sort_values("d_mean")
    ax.errorbar(s.d_mean * (1 + 0.035 * (i - 2.5)), s.sd, yerr=1.96 * s.sd_mcse, ls="none", marker=MK[m], ms=3.2,
                color=MC[m], mfc="none" if m in ("linear", "interaction") else MC[m], elinewidth=0.6, capsize=0, label=m.replace("_", " "))
ax.set_xscale("log"); ax.set_yscale("log")
XT = [5, 10, 20, 40, 80]
ax.xaxis.set_major_locator(FixedLocator(XT)); ax.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT]))
ax.xaxis.set_minor_locator(NullLocator())
ax.yaxis.set_major_locator(FixedLocator([0.1, 0.2, 0.4])); ax.yaxis.set_major_formatter(FixedFormatter(["0.1", "0.2", "0.4"]))
ax.yaxis.set_minor_locator(NullLocator())
ax.set_xlabel("degree $d$ (random-regular, $n{=}2000$)"); ax.set_ylabel("SD of REG-A estimate")
ax.set_title("(a) $\\sigma{=}1$: SD vs leverage formula", loc="left", fontsize=8)
ax.legend(loc="upper left", fontsize=7, ncol=1, handlelength=1.4, labelspacing=0.15, borderaxespad=0.1)

# (b)
CURVED = ["saturating", "sigmoid", "two_hop", "equilibrium"]
v = common.select(c, suite="variance", method="REG-A", sigma=0, p=0.5, gamma=1, mech=CURVED)
r = common.select(c, suite="robust", method="REG-A", sigma=0, p=0.5, gamma=1, design="bernoulli", mech=CURVED)
SE = [("HC1 (sandwich)", "se_hc_rms", v, O["blue"], "o", "-"),
      ("HAC", "se_hac_rms", v, O["orange"], "s", "--"),
      ("model-based", "se_mb_rms", v, O["green"], "^", "-."),
      ("block bootstrap", "se_boot_rms", r, O["red"], "v", ":")]
sd0 = v.set_index(["graph", "mech"]).sd_design0
for label, col, src, colr, mk, ls in SE:
    s = src.set_index(["graph", "mech"])
    ratio = (s[col] / sd0.reindex(s.index)).dropna()
    dm = s.d_mean.reindex(ratio.index)
    bx.plot(dm, ratio, ls="none", marker=mk, ms=2.6, color=colr, alpha=0.45, mec="none")
    grp = np.where(dm < 20, 10.0, np.where(dm < 70, 47.0, 98.0))
    med = ratio.groupby(grp).median()
    bx.plot(med.index, med.values, ls=ls, marker=mk, ms=4.5, color=colr, lw=1.3, mfc="white", label=label, zorder=3)
bx.axhline(1, color="k", lw=0.8, zorder=0)
bx.set_xscale("log"); bx.set_yscale("log")
XT2 = [10, 20, 50, 100]
bx.xaxis.set_major_locator(FixedLocator(XT2)); bx.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT2]))
bx.xaxis.set_minor_locator(NullLocator())
bx.yaxis.set_major_locator(FixedLocator([0.1, 0.2, 0.5, 1, 2, 5])); bx.yaxis.set_major_formatter(FixedFormatter(["0.1", "0.2", "0.5", "1", "2", "5"]))
bx.yaxis.set_minor_locator(NullLocator())
bx.set_xlabel("mean degree $d$ (six main graphs)"); bx.set_ylabel("RMS SE / design SD")
bx.set_title("(b) $\\sigma{=}0$: SE vs design SD", loc="left", fontsize=8)
bx.legend(loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=2, fontsize=7, handlelength=2.0, labelspacing=0.15, columnspacing=1.0)
style.save(fig, a.out)
