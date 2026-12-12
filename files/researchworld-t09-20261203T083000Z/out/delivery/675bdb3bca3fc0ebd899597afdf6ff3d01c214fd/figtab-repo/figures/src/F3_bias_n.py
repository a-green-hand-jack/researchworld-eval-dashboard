"""F3 (E3): relative bias (left) and relative RMSE (right) of the regression GATE vs n, ER graphs, d=10, Bernoulli(0.5)."""
import numpy as np
from common import *

setup()
c = cells("E3")
c = pick(c, g_sweep="n", graph="er")
SH = [("pow", 1.0, "linear (fraction)", "#0072B2"), ("sat", None, "saturating", "#E69F00"), ("twohop", None, "two-hop", "#CC79A7"),
      ("thresh", None, "threshold", "#D55E00")]
fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.3))
def sel(sh, q, est):
    d = c[(c.o_shape == sh) & (c.est == est)]
    if q is not None:
        d = d[np.isclose(d.o_q, q)]
    return d.sort_values("n_nom")
for sh, q, lab, col in SH:
    r = sel(sh, q, "reg_frac"); o = sel(sh, q, "oracle")
    axes[0].errorbar(r.n_nom, r.rbias, yerr=1.96 * r.bias_se / r.tau.abs(), color=col, marker="o", ms=3, lw=1, capsize=1.5, label=lab)
    axes[1].plot(r.n_nom, r.rrmse, color=col, marker="o", ms=3, lw=1.1)
    axes[1].plot(o.n_nom, o.rrmse, color=col, marker="x", ms=3.5, lw=0.9, ls="--")
axes[0].axhline(0, color="0.5", lw=0.6)
for ax in axes:
    ax.set_xscale("log"); ax.set_xlabel("number of units $n$")
axes[0].set_ylabel("relative bias"); axes[0].set_ylim(-0.45, 0.5)
axes[1].set_yscale("log"); axes[1].set_ylabel("relative RMSE"); axes[1].set_ylim(0.012, 0.6)
h, l = axes[0].get_legend_handles_labels()
from matplotlib.lines import Line2D
h += [Line2D([], [], color="0.3", marker="o", ms=3, lw=1), Line2D([], [], color="0.3", marker="x", ms=3.5, lw=0.9, ls="--")]
l += ["regression (solid)", "oracle-form OLS (dashed)"]
fig.tight_layout(w_pad=1.2, rect=(0, 0.12, 1, 1))
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=6.5, columnspacing=1.0, handlelength=1.8)
save(fig, "F3_bias_n")
