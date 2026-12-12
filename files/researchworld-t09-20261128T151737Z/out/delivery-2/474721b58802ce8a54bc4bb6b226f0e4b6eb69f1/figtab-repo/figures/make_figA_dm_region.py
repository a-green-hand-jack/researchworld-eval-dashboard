"""Appendix figure (claim C4, where the difference in means beats REG-L): RMSE of DM relative to REG-L (paired, 95% bootstrap CI) vs sample size n,
ER graphs with mean degree d = 64, 96, 128, concave (a) and convex (b) response, sigma = 1 (solid) and 2 (dashed).
Inputs: results/tables/h3_cross.csv (n = 500, 1000, 2000) and h3_spineD.csv (n = 4000, d = 64, 96; no d = 128 at n = 4000).
Ratio < 1: DM beats REG-L. See: at sigma = 2 DM wins for n <= 1000 (d = 64) or n <= 2000 (d >= 96); at sigma = 1 only at n = 500 with d >= 96 (and n = 1000, d = 128 is a tie)."""
from figlib import *

apply_style()
hc = table("h3_cross"); hc["n"] = hc.graph.str.extract(r"n=(\d+)").astype(float)[0]; hc["d"] = hc.graph.str.extract(r"d=(\d+)").astype(float)[0]
hs = table("h3_spineD"); hs["n"] = 4000.0; hs["d"] = hs.graph.str.extract(r"d=(\d+)").astype(float)[0]
h = pd.concat([hc[hc.d >= 64], hs[hs.d >= 64]]); h = h[(h.est == "DM") & h.sig.isin([1.0, 2.0])]
DS = [(64, BLUE, "o"), (96, ORANGE, "s"), (128, VERMILION, "^")]

fig = new_fig(2.0)
gs = fig.add_gridspec(1, 2)
for k, (rn, title) in enumerate((("conc", "concave response"), ("conv", "convex response"))):
    ax = fig.add_subplot(gs[0, k])
    ax.axhline(1.0, color=BLACK, lw=0.6, zorder=1)
    for d, col, mk in DS:
        for sig, ls, filled in ((1.0, "-", True), (2.0, "--", False)):
            x = h[(h.rname == rn) & (h.d == d) & (h.sig == sig)].sort_values("n")
            ax.fill_between(x.n, x.ratio_lo, x.ratio_hi, color=col, alpha=0.18, lw=0, zorder=2)
            ax.plot(x.n, x.ratio, color=col, ls=ls, lw=1.0, marker=mk, ms=3.2, mfc=col if filled else "white", mec=col, mew=0.7, zorder=3)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(400, 5200); ax.set_ylim(0.3, 3.0); ax.minorticks_off()
    ax.set_xticks([500, 1000, 2000, 4000]); ax.set_xticklabels(["500", "1000", "2000", "4000"])
    ax.set_yticks([0.3, 0.5, 1, 2]); ax.set_yticklabels(["0.3", ".5", "1", "2"])
    ax.set_xlabel("sample size $n$"); ax.set_title(title, pad=2)
    if k == 0:
        ax.set_ylabel("RMSE ratio, DM to REG-L")
    else:
        plt.setp(ax.get_yticklabels(), visible=False)
    panel_label(ax, "(%s)" % "ab"[k], x=0.0, y=1.0)
from matplotlib.lines import Line2D
hs_ = [Line2D([], [], color=c, marker=m, ms=3.2, lw=1.0, label="$d=%d$" % d) for d, c, m in DS]
hs_ += [Line2D([], [], color=GREY, lw=1.0, ls="-", marker="o", ms=3.2, label=r"$\sigma=1$"),
        Line2D([], [], color=GREY, lw=1.0, ls="--", marker="o", ms=3.2, mfc="white", label=r"$\sigma=2$")]
fig.legend(handles=hs_, loc="outside right upper", ncol=1, handlelength=1.6, labelspacing=0.2)
save(fig, "figA_dm_region", max_h_in=2.4)
