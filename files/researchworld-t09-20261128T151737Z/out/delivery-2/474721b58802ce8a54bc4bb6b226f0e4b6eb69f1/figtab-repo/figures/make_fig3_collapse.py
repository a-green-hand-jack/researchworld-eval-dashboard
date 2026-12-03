"""Fig. 3 (claim C3): does the corner coordinate collapse the variance of REG-L across graph families?
Inputs: results/tables/collapse_cells.csv (per cell x graph draw, sigma > 0 as in collapse_summary), collapse_summary.csv.
(a) standardised variance v = n Var(tau_hat) / residual variance vs mean degree, by family;
(b) the same v vs the design-level corner leverage L (set by Z); line: pooled log-log fit on the synthetic families (collapse_summary);
(c) measured sd / predicted sd per family for the leverage-only (iid) prediction and the sandwich prediction.
Stanford3 and ego-Facebook (hollow markers) are held out of the fit."""
import numpy as np
import matplotlib.pyplot as plt
from figlib import *

apply_style()
c = table("collapse_cells")
c = c[(c.var_meas > 0) & (c.sig > 0)].copy()
c["v"] = c.var_meas * c.n / c.resid_var
summ = table("collapse_summary")

FAM = [("er", "ER", BLUE, "o"), ("sbm", "SBM", GREEN, "s"), ("rgg", "RGG", SKY, "^"), ("ba", "BA", ORANGE, "D"),
       ("ws", "WS", VERMILION, "v"), ("stanford3", "Stanford3", BLACK, "P"), ("ego", "ego-FB", PINK, "X")]
REAL = {"stanford3", "ego"}

fig = new_fig(2.3)
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.05])


def scat(ax, x, key):
    for f, lab, col, mk in FAM:
        d = c[c.fam == f]
        hol = f in REAL
        ax.scatter(d[x], d.v, s=8, marker=mk, facecolor="none" if hol else col, edgecolor=col, linewidth=0.6 if hol else 0.0,
                   alpha=0.85, label=lab, zorder=3)


ax = fig.add_subplot(gs[0, 0])
scat(ax, "dmean", "a")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("mean degree $d$"); ax.set_ylabel(r"$n\,{\rm Var}(\hat\tau)\,/\,\hat\sigma_e^2$")
ax.set_xticks([5, 10, 20, 50, 100]); ax.set_xticklabels(["5", "10", "20", "50", "100"]); ax.minorticks_off()
ax.set_yticks([20, 100, 500, 3000]); ax.set_yticklabels(["20", "100", "500", "3000"])
ax.legend(loc="upper left", ncol=1, handletextpad=0.1, labelspacing=0.15, markerscale=1.2, borderaxespad=0.1)
panel_label(ax, "(a)", x=0.0, y=1.0)

ax = fig.add_subplot(gs[0, 1], sharey=ax)
scat(ax, "L_th", "b")
xs = np.array([c.L_th.min(), c.L_th.max()])
fit = summ[(summ.predictor == "fit:L_th") & (summ.group == "synthetic")].iloc[0]
rh = summ[(summ.predictor == "fit:L_th") & (summ.group == "real_heldout")].iloc[0]
ax.plot(xs, xs, color=BLACK, lw=0.6, ls="--", zorder=2)
ax.plot(xs, np.exp(fit.intercept) * xs ** fit.slope, color=BLACK, lw=1.0, zorder=2)
ax.set_xscale("log")
ax.set_xlabel(r"corner leverage $L$ (design-level)")
ax.set_xticks([20, 50, 100, 200, 300]); ax.set_xticklabels(["20", "50", "100", "200", "300"]); ax.minorticks_off()
plt.setp(ax.get_yticklabels(), visible=False)
ax.text(0.97, 0.05, "synthetic fit $R^2$=%.2f\nheld-out real $R^2$=%.2f" % (fit.r2, rh.r2), transform=ax.transAxes, ha="right", va="bottom",
        fontsize=MIN_PT, linespacing=1.15)
panel_label(ax, "(b)", x=0.0, y=1.0)

ax = fig.add_subplot(gs[0, 2])
ax.axvspan(0.7, 1.4, color="#e6e6e6", lw=0, zorder=0)
ax.axvline(1.0, color=BLACK, lw=0.5)
ypos = np.arange(len(FAM))[::-1]
for k, (f, lab, col, mk) in enumerate(FAM):
    for pred, off, fill, m2 in (("V_iid", 0.17, "white", "o"), ("V_sand", -0.17, col, "o")):
        r = summ[(summ.group == f) & (summ.predictor == pred)].iloc[0]
        ax.errorbar(r.sd_ratio_mean, ypos[k] + off, xerr=r.sd_ratio_sd, fmt="o", ms=3.2, mfc=fill, mec=col, mew=0.7, color=col,
                    elinewidth=0.7, capsize=0, zorder=3)
ax.set_yticks(ypos); ax.set_yticklabels([l for _, l, _, _ in FAM])
for t, (f, lab, col, mk) in zip(ax.get_yticklabels(), FAM):
    if f in REAL:
        t.set_fontstyle("italic")
ax.set_xlim(0.5, 3.4)
ax.set_xlabel("measured sd / predicted sd")
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", ms=3.2, mfc="white", mec=BLACK, color=BLACK, lw=0.7, label="leverage only"),
                   Line2D([], [], marker="o", ms=3.2, color=BLACK, lw=0.7, label="sandwich")],
          loc="lower right", handlelength=1.4, borderaxespad=0.1)
panel_label(ax, "(c)", x=0.0, y=1.0)

save(fig, "fig3_collapse", max_h_in=2.4)
