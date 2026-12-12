"""Fig. A7 (claim: the bias of the regression estimate grows with the curvature M of the response much faster than its
SD, so it overtakes the SD at a small M when the noise is absent and at a moderate M when it is not; the interval with
the stated bound keeps coverage at a width).

Curvature sweep (rev. 13, results/rev13/curve_cells.csv and curve_overtake.csv): the response f(x) saturates with
strength kappa, M = kappa^2 / log(1 + kappa) is its curvature sup |f''|; ten degree graphs (random-regular and
Erdos-Renyi, d = 5..80, n = 2000), REG-A, p = 1/2, 500 replications per cell. kappa = 0 (M = 0) cannot sit on the log axis.
(a), (b) exact projection bias |bias_exact| (solid) and SD of the estimate (dashed) against M, noise sigma = 0 and 1,
    one colour per degree d; random-regular graphs carry the markers, Erdos-Renyi graphs are the thin lines without
    markers. The black x (random-regular) and + (Erdos-Renyi) is M_overtake (|bias| = SD, linear in M between grid
    points); its bracket of grid points is in the table (curve_overtake.csv). The dotted vertical line is the saturating shape of the
    main grid (kappa = 4, M = 9.94).
(c) coverage of HC1 and of the bounded interval at the true M, sigma = 1 (solid; line: median over the ten graphs,
    band: minimum to maximum) and sigma = 0 (dashed, medians).
(d) half-width of the bounded interval over that of HC1, median over graphs (band: min to max), sigma = 1 and 0.
Usage: python3 figA7_curvature_sweep.py [--out figA7_curvature_sweep.pdf]
"""
import argparse, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter
import common, style

R = common.RESULTS
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA7_curvature_sweep.pdf")
ap.add_argument("--cells", default=os.path.join(R, "rev13", "curve_cells.csv"))
ap.add_argument("--overtake", default=os.path.join(R, "rev13", "curve_overtake.csv"))
a = ap.parse_args()
style.apply()
O = style.OKABE
c = pd.read_csv(a.cells)
ov = pd.read_csv(a.overtake)
c = c[c.kappa > 0]
DS = [5, 10, 20, 40, 80]
COL = {5: O["sky"], 10: O["green"], 20: O["orange"], 40: O["red"], 80: O["black"]}
MK = {5: "o", 10: "s", 20: "^", 40: "v", 80: "D"}
M_SAT = 4 ** 2 / np.log(5)

fig, axs = plt.subplots(2, 2, figsize=(style.FULL, 4.6), gridspec_kw={"wspace": 0.3, "hspace": 0.42})
for ax, sg in zip(axs[0], (0, 1)):
    for d in DS:
        for fam in ("er", "rr"):
            g = c[(c.d == d) & (c.family == fam) & (c.sigma == sg)].sort_values("M_true")
            kw = dict(color=COL[d], lw=0.8) if fam == "er" else dict(color=COL[d], lw=1.3, marker=MK[d], ms=3, mfc=COL[d])
            ax.plot(g.M_true, g.bias_exact.abs(), ls="-", label=f"{d}" if fam == "rr" else None, **kw)
            ax.plot(g.M_true, g.sd, ls=(0, (3, 1.5)), color=COL[d], lw=kw["lw"])
            o = ov[(ov.d == d) & (ov.family == fam) & (ov.sigma == sg)].iloc[0]
            y = np.interp(o.M_overtake, g.M_true, g.sd)
            ax.plot([o.M_overtake], [y], color="k", marker="x" if fam == "rr" else "+", ms=5, mew=1.2, ls="none", zorder=5)
    ax.axvline(M_SAT, color="0.5", lw=0.8, ls=":")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("curvature $M$ of the response")
    ax.set_title(f"({'ab'[sg]}) noise $\\sigma={sg}$", loc="left")
axs[0, 0].set_ylabel("|bias| (solid), SD (dashed)")
axs[0, 0].legend(title="degree $d$", ncol=1, loc="upper left", fontsize=7, title_fontsize=7, handlelength=2.2, borderaxespad=0.1,
                 labelspacing=0.2)

# (c) coverage, (d) width ratio
cx, wx = axs[1]
for sg, ls in ((1, "-"), (0, (0, (3, 1.5)))):
    s = c[c.sigma == sg]
    for col, key, lab, colr, mk in (("cov_hc1", "HC1", "HC1", O["black"], "o"), ("cov_bound", "B", "bounded, true curvature", O["red"], "v")):
        gb = s.groupby("M_true")[col].agg(["min", "median", "max"])
        cx.plot(gb.index, gb["median"], ls=ls, color=colr, marker=mk, ms=3, mfc=colr if sg == 1 else "white",
                label=f"{lab}, $\\sigma={sg}$")
        if sg == 1:
            cx.fill_between(gb.index, gb["min"], gb["max"], color=colr, alpha=0.15, lw=0)
    gr = s.groupby("M_true").hw_ratio.agg(["min", "median", "max"])
    wx.plot(gr.index, gr["median"], ls=ls, color=O["red"], marker="v", ms=3, mfc=O["red"] if sg == 1 else "white")
    if sg == 1:
        wx.fill_between(gr.index, gr["min"], gr["max"], color=O["red"], alpha=0.15, lw=0)
cx.axhline(0.95, color="0.5", lw=0.7, ls=":")
wx.axhline(1.0, color="0.5", lw=0.7, ls=":")
for ax in (cx, wx):
    ax.axvline(M_SAT, color="0.5", lw=0.8, ls=":")
    ax.set_xscale("log")
    ax.set_xlabel("curvature $M$ of the response")
cx.set_ylim(-0.03, 1.05)
cx.set_ylabel("coverage")
wx.set_yscale("log")
wx.set_ylabel("width over HC1 width")
cx.set_title("(c) coverage of the 95% interval", loc="left")
wx.set_title("(d) width of the bounded interval", loc="left")
h, l = cx.get_legend_handles_labels()
fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.05, 0.03), ncol=2, fontsize=7, handlelength=2.6, columnspacing=1.5)
plain = FuncFormatter(lambda v, _: f"{v:g}")   # plain numbers on log axes (mathtext exponents would print at 0.7x)
for ax in axs.ravel():
    ax.xaxis.set_major_formatter(plain); ax.xaxis.set_minor_formatter(NullFormatter())
for ax in (axs[0, 0], axs[0, 1], wx):
    ax.yaxis.set_major_formatter(plain); ax.yaxis.set_minor_formatter(NullFormatter())
style.save(fig, a.out)
