"""Fig. 6 (claim: standard intervals under-cover because of bias; the interval with a stated curvature bound M restores
coverage, at a width).

Degree-sweep cells (er/rr, d = 5..80, p in {.1,.3,.5,.7,.9}; 50 cells per mechanism, 500 replications each),
REG-A. Markers: median over cells; bars: interquartile range over cells.
(a) coverage of HC1, H6, H6b (results/rev9/h6_cells.csv) and of the H9 interval at the true curvature M_true and at
    0.5 M_true (results/rev10/h9_cells.csv). The oracle interval (centred at the estimate, half-width 1.96 x the true SD of
    the estimate; results/rev9/h7_cells.csv, gamma = 1, the six main graphs, so its cells differ from the others) is marked.
    The dashed line is the nominal 0.95. For two_hop and equilibrium the response is not a function of the treated
    fraction alone, there is no M_true (empty in h9_cells.csv) and no H9 interval is drawn.
(b) median-over-cells half-width ratio to HC1 for the same intervals, log-y.
Usage: python3 fig6_intervals.py [--out fig6_intervals.pdf]
"""
import argparse, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

R = common.RESULTS
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="fig6_intervals.pdf")
ap.add_argument("--h6", default=os.path.join(R, "rev9", "h6_cells.csv"))
ap.add_argument("--h9", default=os.path.join(R, "rev10", "h9_cells.csv"))
ap.add_argument("--h7", default=os.path.join(R, "rev9", "h7_cells.csv"))
a = ap.parse_args()
style.apply()
O = style.OKABE
h6, h9, h7 = pd.read_csv(a.h6), pd.read_csv(a.h9), pd.read_csv(a.h7)
MECH = ["linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium"]

# per (mech, interval): vector of cell values
cov, ratio = {}, {}
for iv in ["HC1", "H6", "H6b"]:
    s = h6[h6.interval == iv]
    for m in MECH:
        x = s[s.mech == m]
        cov[iv, m] = x.coverage.to_numpy()
        ratio[iv, m] = x.halfwidth_ratio_hc1.to_numpy()
for iv, cc, hw in [("H9", "cov_Mtrue", "hw_Mtrue"), ("H9/2", "cov_half_Mtrue", "hw_half_Mtrue")]:
    for m in MECH:
        x = h9[(h9.mech == m) & h9[cc].notna()]
        cov[iv, m] = x[cc].to_numpy()
        ratio[iv, m] = (x[hw] / x.hw_HC1).to_numpy()
orc = h7[(h7.estimator == "REG-A") & (h7.interval == "oracle") & (h7.gamma == 1)]
hc7 = h7[(h7.estimator == "REG-A") & (h7.interval == "HC1") & (h7.gamma == 1)]

SER = [("HC1", "HC1", O["black"], "o", None), ("H6", "quadratic gap", O["sky"], "s", None), ("H6b", "hop spread", O["green"], "^", None),
       ("H9", "bounded, true curvature", O["red"], "v", None), ("H9/2", "bounded, half the true curvature", O["orange"], "D", None)]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.FULL, 2.5), gridspec_kw={"wspace": 0.28})
off = np.linspace(-0.3, 0.3, len(SER))
for k, (key, lab, col, mk, _) in enumerate(SER):
    for panel, store in ((ax, cov), (bx, ratio)):
        xs, md, lo, hi = [], [], [], []
        for i, m in enumerate(MECH):
            v = store[key, m]
            if len(v) == 0:
                continue
            if panel is bx and key == "HC1":
                continue
            xs.append(i + off[k]); md.append(np.median(v)); lo.append(np.percentile(v, 25)); hi.append(np.percentile(v, 75))
        if not xs:
            continue
        md, lo, hi = map(np.array, (md, lo, hi))
        panel.errorbar(xs, md, yerr=[md - lo, hi - md], ls="none", marker=mk, ms=3.8, color=col, elinewidth=0.9, capsize=0,
                       label=lab if panel is ax else None)
for i, m in enumerate(MECH):
    v = orc[orc.mech == m].coverage
    w = hc7[hc7.mech == m].coverage
    ax.plot([i - 0.44, i + 0.44], [w.median()] * 2, color="0.55", lw=2.4, zorder=0, solid_capstyle="butt",
            label="HC1, main graphs" if i == 0 else None)
    ax.plot([i - 0.44, i + 0.44], [v.median()] * 2, color="k", lw=1.0, ls=(0, (3, 1.2)), zorder=0,
            label="oracle SD, main graphs" if i == 0 else None)
ax.axhline(0.95, color="0.5", lw=0.7, ls=":")
bx.axhline(1.0, color="0.5", lw=0.7, ls=":")
for panel in (ax, bx):
    panel.set_xticks(range(len(MECH)))
    panel.set_xticklabels([m.replace("_", " ") for m in MECH], rotation=35, ha="right", fontsize=7)
    panel.set_xlim(-0.55, len(MECH) - 0.45)
ax.set_ylim(-0.03, 1.05); ax.set_ylabel("coverage (nominal 0.95)")
ax.set_title("(a) coverage", loc="left", fontsize=8)
bx.set_yscale("log"); bx.set_ylabel("half-width / HC1 half-width")
bx.yaxis.set_major_locator(FixedLocator([1, 2, 5, 10])); bx.yaxis.set_major_formatter(FixedFormatter(["1", "2", "5", "10"]))
bx.yaxis.set_minor_locator(NullLocator())
bx.set_title("(b) width", loc="left", fontsize=8)
for i in (4, 5):
    ax.annotate("no $M$", (i + 0.3, 0.02), fontsize=7, ha="center", color=O["red"])
h, l = ax.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=2, fontsize=7, handlelength=1.6, labelspacing=0.2, columnspacing=1.0)
style.save(fig, a.out)
