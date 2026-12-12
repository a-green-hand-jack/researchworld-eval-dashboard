"""Appendix figure (claim C5, two-dimensional map): normalised RMSE (RMSE/2) of three estimators when the response has an omitted 2-hop range w2 (rows) and the observed
graph is rewired in a fraction q of its edges (columns). Input: results/tables/stress_summary.csv (block `map`, pooled over 4 graphs; sigma = 1).
Panels: REG-L concave, REG-L convex, REG-O concave (oracle curvature), Hajek kappa' = 0.25 concave. Common colour scale. Numbers in cells are the normalised RMSE."""
from figlib import *
from matplotlib.colors import LogNorm

apply_style()
s = table("stress_summary"); s = s[s.block == "map"].copy()
s["resp"] = s.scen.str.split(".").str[0]
PAN = [("L", "conc", "REG-L, concave"), ("L", "conv", "REG-L, convex"), ("O", "conc", "REG-O, concave"), ("HJ25", "conc", r"Hájek $\kappa'$=.25, concave")]
W2 = sorted(s.w2.unique()); Q = sorted(s.q.unique())
norm = LogNorm(vmin=0.03, vmax=1.2)

fig = new_fig(2.0)
gs = fig.add_gridspec(1, 4)
for k, (e, r, title) in enumerate(PAN):
    ax = fig.add_subplot(gs[0, k])
    x = s[(s.est == e) & (s.resp == r)].pivot(index="w2", columns="q", values="nrmse").reindex(index=W2, columns=Q)
    im = ax.imshow(x.values, origin="lower", aspect="auto", cmap="viridis_r", norm=norm)
    for i in range(len(W2)):
        for j in range(len(Q)):
            v = x.values[i, j]
            ax.text(j, i, ("%.2f" % v).lstrip("0") if v < 1 else "%.1f" % v, ha="center", va="center", fontsize=MIN_PT,
                    color="white" if norm(v) > 0.55 else "black")
    ax.set_xticks(range(len(Q))); ax.set_xticklabels(["0", ".05", ".1", ".2", ".4"]); ax.set_yticks(range(len(W2)))
    ax.set_yticklabels(["%g" % w for w in W2] if k == 0 else [])
    ax.set_xlabel("rewired share $q$"); ax.set_title(title, pad=2, fontsize=MIN_PT)
    if k == 0:
        ax.set_ylabel("omitted 2-hop weight $w_2$")
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
cb = fig.colorbar(im, ax=fig.axes, location="right", fraction=0.04, pad=0.02)
cb.set_label("normalised RMSE"); cb.set_ticks([0.03, 0.1, 0.3, 1]); cb.set_ticklabels(["0.03", "0.1", "0.3", "1"]); cb.ax.minorticks_off()
save(fig, "figA_stress_map", max_h_in=2.4)
