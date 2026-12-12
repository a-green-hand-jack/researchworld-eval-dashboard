"""Fig. 4 (claim C4): RMSE of design-based estimators relative to REG-L (paired draws, 95% bootstrap CI over replicates).
ratio = RMSE(estimator) / RMSE(REG-L) on the same assignments; ratio < 1: the estimator beats REG-L.
Inputs: results/tables/h3_spineD.csv (n = 4000 ER graphs, d = 4..96), h3_cross.csv (sigma = 0.05..0.5 at d <= 12).
(c) shows the strict estimator at d = 4, 8, 12 (n = 4000, concave); relaxed Hajek and DM at d = 8.
A point is drawn only where the estimator was defined in >= 95% of replicates (`kept`); otherwise a cross on the top edge marks
'undefined' (no unit has an all-treated or all-control neighbourhood). sigma = 0 is not drawn: Hajek-strict is then exact."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from figlib import *

apply_style()
KEPT_MIN = 0.95
YLO, YHI = 0.08, 25.0
hD = table("h3_spineD"); hD["d"] = hD.graph.str.extract(r"d=(\d+)").astype(float)[0]; hD["n"] = 4000
hC = table("h3_cross"); hC["d"] = hC.graph.str.extract(r"d=(\d+)").astype(float)[0]
hC["n"] = hC.graph.str.extract(r"n=(\d+)").astype(float)[0]
ESTS = ["HJ0", "HJ25", "DM"]   # Hajek strict and relaxed (kappa' = 0.25) and the difference in means; HJ10 is in the appendix tables

fig = new_fig(2.35)
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1])


def draw(ax, d, xcol, est, filled, ls):
    st = EST[est]
    d = d.sort_values(xcol)
    ok = d.kept >= KEPT_MIN
    g = d[ok]
    ax.fill_between(g[xcol], g.ratio_lo, g.ratio_hi, color=st["color"], alpha=0.18, lw=0, zorder=2)
    ax.plot(g[xcol], g.ratio, color=st["color"], ls=ls, lw=1.0, marker=st["marker"], ms=3.0,
            mfc=st["color"] if filled else "white", mec=st["color"], mew=0.7, zorder=3)
    bad = d[~ok]
    ax.plot(bad[xcol], np.full(len(bad), YHI * 0.85), ls="none", marker="x", ms=3, mew=0.8, color=st["color"], zorder=3)


for k, (rn, title) in enumerate((("conc", "concave response"), ("conv", "convex response"))):
    ax = fig.add_subplot(gs[0, k])
    ax.axhline(1.0, color=BLACK, lw=0.6, zorder=1)
    for sig, filled, ls in ((0.5, True, "-"), (2.0, False, "--")):
        for e in ESTS:
            d = hD[(hD.est == e) & (hD.rname == rn) & (hD.sig == sig)]
            draw(ax, d, "d", e, filled, ls)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(3.5, 110); ax.set_ylim(YLO, YHI)
    ax.set_xticks([4, 8, 16, 32, 64, 96]); ax.set_xticklabels(["4", "8", "16", "32", "64", "96"]); ax.minorticks_off()
    ax.set_yticks([0.1, 0.3, 1, 3, 10]); ax.set_yticklabels(["0.1", "0.3", "1", "3", "10"])
    ax.set_xlabel("mean degree $d$")
    if k == 0:
        ax.set_ylabel(r"RMSE ratio to REG-L")
    else:
        plt.setp(ax.get_yticklabels(), visible=False)
    ax.set_title(title, loc="center", pad=2)
    panel_label(ax, "(%s)" % "ab"[k], x=0.0, y=1.0)

# (c) vs sigma, concave, n = 4000 (h3_cross for sigma <= 0.5, h3_spineD for sigma >= 1; sigma = 0.5 from both, cross shown)
# Hajek-strict at d = 4, 8, 12 (the degrees of the noise crossover); Hajek-relaxed and DM at d = 8 only
ax = fig.add_subplot(gs[0, 2])
ax.axhline(1.0, color=BLACK, lw=0.6, zorder=1)
def sig_series(e, dd):
    a = hC[(hC.est == e) & (hC.rname == "conc") & (hC.d == dd) & (hC.n == 4000)]
    b = hD[(hD.est == e) & (hD.rname == "conc") & (hD.d == dd) & (hD.sig >= 1.0)]
    return pd.concat([a, b])
for e in ("HJ25", "DM"):
    draw(ax, sig_series(e, 8), "sig", e, True, "-")
DLS = {4: ":", 8: "-", 12: "--"}
for dd in (12, 4, 8):
    draw(ax, sig_series("HJ0", dd), "sig", "HJ0", dd == 8, DLS[dd])
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(YLO, YHI); ax.set_xlim(0.04, 2.6)
ax.set_xticks([0.05, 0.1, 0.3, 1, 2]); ax.set_xticklabels(["0.05", "0.1", "0.3", "1", "2"]); ax.minorticks_off()
plt.setp(ax.get_yticklabels(), visible=False)
ax.set_xlabel(r"noise scale $\sigma$")
ax.set_title("concave response", loc="center", pad=2)
panel_label(ax, "(c)", x=0.0, y=1.0)

axa, axb = fig.axes[0], fig.axes[1]
axa.legend(handles=[Line2D([], [], color=EST[e]["color"], marker=EST[e]["marker"], ms=3, lw=1.0, label=EST[e]["label"]) for e in ESTS],
           loc="lower left", handlelength=1.8, borderaxespad=0.1)
axb.legend(handles=[Line2D([], [], color=GREY, lw=1.0, ls="-", marker="o", ms=3, label=r"$\sigma=0.5$"),
                    Line2D([], [], color=GREY, lw=1.0, ls="--", marker="o", ms=3, mfc="white", label=r"$\sigma=2$"),
                    Line2D([], [], color=GREY, lw=0, marker="x", ms=3, mew=0.8, label="undefined")],
           loc="lower left", handlelength=1.8, borderaxespad=0.1)
axc = fig.axes[2]
axc.legend(handles=[Line2D([], [], color=GREY, lw=1.0, ls=DLS[dd], label="$d=%d$" % dd) for dd in (4, 8, 12)],
           loc="lower right", handlelength=2.2, borderaxespad=0.1, labelspacing=0.15, title="Hájek (strict)", title_fontsize=MIN_PT, alignment="right")
save(fig, "fig4_crossover", max_h_in=2.4)
