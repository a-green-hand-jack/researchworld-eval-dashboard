"""Appendix figure (claim C8, graph-cluster randomisation): RMSE of REG-L under GCR relative to Bernoulli(0.5) REG-L on the same graph and response.
Input: results/tables/gcr_summary.csv (est = L, concave response; one point per graph x cluster resolution `res`; res = 0 is Bernoulli, ratio 1).
(a) ratio vs cluster resolution; (b) ratio vs the measured cut share (share of edges cut by the clusters, `cut`; 1 = Bernoulli).
Hollow markers and dashed lines: the strongly clusterable SBM (r = 100, 300, 1000), added post hoc (`gcr2`, deviation 11); filled: declared grid.
Ratio < 1: cluster randomisation lowers the error."""
from figlib import *

apply_style()
g = table("gcr_summary"); g = g[(g.est == "L") & (g.rname == "conc")].copy()
FAM = [("ER", "er:n=4000,d=16", BLUE, "o", False), ("RGG", "rgg:n=4000,d=16", SKY, "^", False), ("WS", "ws:n=4000,k=16,b=0.1", VERMILION, "v", False),
       ("Stanford3 ($n$=4000)", "stanford3:n=4000", BLACK, "s", False), ("ego-FB", "ego", PINK, "X", False)]
SBM = [(1, "r=1"), (3, "r=3"), (10, "r=10"), (30, "r=30")]
PH = [100, 300, 1000]

fig = new_fig(2.4)
gs = fig.add_gridspec(1, 2, width_ratios=[1, 1])
axa = fig.add_subplot(gs[0, 0]); axb = fig.add_subplot(gs[0, 1])
RES = sorted(g.res.unique()); xr = {r: i for i, r in enumerate(RES)}
GSBM = [(f"sbm:n=4000,k=40,d=16,r={r}", r) for r in [1, 3, 10, 30, 100, 300, 1000]]
sh = {r: c for r, c in zip([1, 3, 10, 30, 100, 300, 1000], ["#c9e4d9", "#9bd0bc", "#4fb893", GREEN, GREEN, GREEN, GREEN])}


def curve(d, col, mk, hollow, ls, lab, lw=1.0):
    d = d.sort_values("res")
    axa.plot(d.res.map(xr), d.rmse_ratio, color=col, ls=ls, lw=lw, marker=mk, ms=3.2, mfc="white" if hollow else col, mec=col, mew=0.7,
             label=lab, zorder=3)
    axb.plot(d.cut, d.rmse_ratio, color=col, ls="none", marker=mk, ms=3.2, mfc="white" if hollow else col, mec=col, mew=0.7, zorder=3)


for lab, spec, col, mk, hollow in FAM:
    curve(g[g.graph == spec], col, mk, hollow, "-", lab)
for spec, r in GSBM:
    ph = r in PH
    curve(g[g.graph == spec], sh[r] if not ph else GREEN, "o" if not ph else "D", ph, "--" if ph else "-",
          None, lw=0.9 if not ph else 1.0)
for ax in (axa, axb):
    ax.axhline(1.0, color=BLACK, lw=0.6, zorder=1); ax.set_yscale("log"); ax.set_ylim(0.1, 3.2)
    ax.set_yticks([0.1, 0.3, 1, 3]); ax.set_yticklabels(["0.1", "0.3", "1", "3"]); ax.minorticks_off()
axa.set_xticks(range(len(RES))); axa.set_xticklabels(["Bern."] + ["%g" % r for r in RES[1:]]); axa.set_xlabel("cluster resolution")
axa.set_ylabel("RMSE ratio to Bernoulli REG-L")
axb.set_xlabel("measured cut share"); axb.set_xlim(0.0, 1.05); plt.setp(axb.get_yticklabels(), visible=False)
# SBM legend entries, one proxy per family
from matplotlib.lines import Line2D
h, l = axa.get_legend_handles_labels()
h += [Line2D([], [], color=GREEN, marker="o", ms=3.2, lw=1.0), Line2D([], [], color=GREEN, marker="D", ms=3.2, lw=1.0, ls="--", mfc="white")]
l += ["SBM, $r\\leq$30 (shades)", "SBM, $r\\geq$100 (post hoc)"]
fig.legend(h, l, loc="outside lower center", ncol=4, handlelength=1.8, labelspacing=0.15, columnspacing=1.0)
panel_label(axa, "(a)", x=0.0, y=1.0); panel_label(axb, "(b)", x=0.0, y=1.0)
save(fig, "figA_gcr", max_h_in=2.4)
