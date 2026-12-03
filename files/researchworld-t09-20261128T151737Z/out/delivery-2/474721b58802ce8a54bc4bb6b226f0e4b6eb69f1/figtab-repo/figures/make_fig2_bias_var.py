"""Fig. 2 (claims C1, C2): (a) predicted vs measured bias, (b) measured / predicted sd vs degree, (c) bias/sd regime map.
Inputs: results/tables/spine_spine{N,D,P,K}.csv (REG-L rows). Nothing is fitted here."""
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from figlib import *

apply_style()
spine = {s: table(f"spine_spine{s}") for s in "NDPK"}
L = {s: d[d.est == "L"].copy() for s, d in spine.items()}

fig = new_fig(2.35)
gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 1.05])

# ---- (a) predicted vs measured bias (REG-L; exact projection on the x axis, nothing fitted)
ax = fig.add_subplot(gs[0, 0])
allL = pd.concat([d.assign(suite=s) for s, d in L.items()])
allL["n_"] = allL.graph.str.extract(r"n=(\d+)").astype(float)[0]
allL = allL[allL.bias_pred.notna()]
lim = (-0.33, 0.02)
ax.plot(lim, lim, color=BLACK, lw=0.6, zorder=1)
ns = sorted(allL.n_.unique())
cmap = mpl.colormaps["Blues"]
for sig, mk in ((0.0, "o"), (None, "s")):
    d = allL[allL.sig == 0] if sig == 0.0 else allL[allL.sig > 0]
    col = d.n_.map(lambda v: cmap(0.3 + 0.7 * ns.index(v) / (len(ns) - 1)))
    ax.errorbar(d.bias_pred, d.bias, yerr=1.96 * d.bias_se, fmt="none", ecolor="#999999", elinewidth=0.5, capsize=0, zorder=2)
    ax.scatter(d.bias_pred, d.bias, c=list(col), marker=mk, s=11 if mk == "o" else 9, edgecolor=BLACK, linewidth=0.3, zorder=3,
               label=r"$\sigma=0$" if sig == 0.0 else r"$\sigma>0$")
ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("predicted bias (exact projection)")
ax.set_ylabel(r"measured bias of $\hat\tau$ ($\tau=2$)")
ax.set_aspect("equal", adjustable="box")
ax.legend(loc="lower right", handletextpad=0.1, markerscale=1.0)
# n key as a small colour strip
sm = mpl.cm.ScalarMappable(norm=mpl.colors.LogNorm(min(ns), max(ns)), cmap=mpl.colors.LinearSegmentedColormap.from_list("n", [cmap(0.3), cmap(1.0)]))
cb = fig.colorbar(sm, ax=ax, orientation="horizontal", location="top", fraction=0.045, pad=0.02, aspect=18)
cb.set_label(r"$n$ (marker colour)", labelpad=1); cb.set_ticks([500, 2000, 16000]); cb.set_ticklabels(["500", "2k", "16k"])
cb.ax.tick_params(length=1.5, pad=1); cb.ax.minorticks_off()
panel_label(ax, "(a)", x=0.0, y=1.0)

# ---- (b) measured sd / predicted sd vs d
ax = fig.add_subplot(gs[0, 1])
D = L["D"].copy()
D["d"] = D.graph.str.extract(r"d=(\d+)").astype(float)[0]
D = D[~((D.rname == "lin") & (D.sig == 0))]   # linear response at sigma = 0: sd = 0, both ratios undefined (noted in the panel)
D["iid"] = D.sd / D.sd_pred_iid
ax.axhspan(0.7, 1.4, color="#e6e6e6", lw=0, zorder=0)
ax.axhline(1.0, color=BLACK, lw=0.5, zorder=1)
for name, m, col, mk in (("sigma0", D.sig == 0, BLUE, "o"), ("sigmap", D.sig > 0, VERMILION, "s")):
    d = D[m]
    ax.scatter(d.d, d.sd_ratio, s=7, marker=mk, color=col, linewidth=0, alpha=0.6, zorder=3)
    ax.scatter(d.d, d.iid, s=9, marker=mk, facecolor="none", edgecolor=col, linewidth=0.5, alpha=0.8, zorder=3)
    med_s = d.groupby("d").sd_ratio.median(); med_i = d.groupby("d").iid.median()
    ax.plot(med_s.index, med_s.values, color=col, lw=1.1, zorder=4)
    ax.plot(med_i.index, med_i.values, color=col, lw=1.1, ls="--", zorder=4)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks([4, 8, 16, 32, 64, 96]); ax.set_xticklabels(["4", "8", "16", "32", "64", "96"])
ax.set_yticks([0.5, 1, 2, 5, 10, 20]); ax.set_yticklabels(["0.5", "1", "2", "5", "10", "20"])
ax.minorticks_off()
ax.set_ylim(0.36, 22)
ax.set_xlabel("mean degree $d$")
ax.set_ylabel("measured sd / predicted sd")
from matplotlib.lines import Line2D
h = [Line2D([], [], color=BLUE, marker="o", ms=3, lw=0, label=r"$\sigma=0$"), Line2D([], [], color=VERMILION, marker="s", ms=3, lw=0, label=r"$\sigma>0$"),
     Line2D([], [], color=BLACK, lw=1.1, label="sandwich"), Line2D([], [], color=BLACK, lw=1.1, ls="--", label="iid leverage")]
ax.legend(handles=h, loc="upper left", ncol=1, handlelength=1.3)
ax.text(96, 0.67, "[0.7, 1.4]", ha="right", va="top", fontsize=MIN_PT, color="#555555")
ax.text(3.7, 0.67, "linear, $\\sigma=0$:\nundefined", ha="left", va="top", fontsize=MIN_PT, color="#555555", linespacing=1.1)
panel_label(ax, "(b)", x=0.0, y=1.0)

# ---- (c) regime map bias / sd, n = 4000, concave response
ax = fig.add_subplot(gs[0, 2])
M = L["D"][L["D"].rname == "conc"].copy()
M["d"] = M.graph.str.extract(r"d=(\d+)").astype(float)[0]
piv = M.pivot_table(index="sig", columns="d", values="bias_over_sd")
lg = np.log10(piv.values)
norm = mpl.colors.TwoSlopeNorm(vmin=-0.5, vcenter=0.0, vmax=1.8)
im = ax.imshow(lg, origin="lower", aspect="auto", cmap="PuOr_r", norm=norm, interpolation="nearest")
ax.set_xticks(range(len(piv.columns))); ax.set_xticklabels([str(int(x)) for x in piv.columns])
for lab in ax.get_xticklabels()[1::2]:
    lab.set_visible(False)
ax.set_yticks(range(len(piv.index))); ax.set_yticklabels([f"{s:g}" for s in piv.index])
ax.set_xlabel("mean degree $d$"); ax.set_ylabel(r"noise scale $\sigma$")
# mark bias-dominated cells (bias/sd > 1) with a dot
for i in range(lg.shape[0]):
    for j in range(lg.shape[1]):
        if lg[i, j] > 0:
            ax.plot(j, i, marker="o", ms=1.6, color="white" if lg[i, j] > 0.9 else BLACK, lw=0)
for s in ax.spines.values():
    s.set_visible(True)
cb = fig.colorbar(im, ax=ax, fraction=0.06, pad=0.02)
cb.set_label(r"$|{\rm bias}|/{\rm sd}$ (REG-L)", labelpad=1)
cb.set_ticks([np.log10(x) for x in (0.5, 1, 3, 10, 30)]); cb.set_ticklabels(["0.5", "1", "3", "10", "30"])
cb.ax.minorticks_off()
panel_label(ax, "(c)", x=0.0, y=1.0)

save(fig, "fig2_bias_var", max_h_in=2.4)
