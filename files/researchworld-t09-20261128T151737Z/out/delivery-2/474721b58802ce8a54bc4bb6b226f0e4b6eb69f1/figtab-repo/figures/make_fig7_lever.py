"""Fig. 7 (claim C8, H9''): the design lever -- randomising treatment probabilities by cluster (cluster-level p, graph-cluster randomisation, GCR) against Bernoulli(1/2).
Inputs (all est == L, REG-L): results/tables/h9z_effects.csv (held-out suite h9z), corner_mass_h9z.csv (rho, purity, K of the designs; carried in h9z_effects),
corner_dev.csv (development cells, not a test), h9z_summary.csv (pooled Spearman and its cluster-bootstrap interval), h9z_se.csv (s.e. / MC sd).
(a) relative reduction of |bias| against Bernoulli(1/2) vs corner mass rho (log x): held-out cells with |bias_Bern| > .1 (108 cells, 36 groups of graph x response x sigma),
    colour = design, marker = graph; grey dots behind: the 346 development cells (h9, h9y, gcr, gcr2) with |bias_Bern| > .1 and a non-Bernoulli design.
(b) RMSE of REG-L relative to Bernoulli(1/2) (log y) vs purity of the clusters, held-out cells; colour = design, marker = graph; hollow = fewer than 20 clusters (K <= 16),
    filled = K >= 41 (K is a property of the graph and clustering); designs are shifted by +-0.012 in purity to separate them.
(c) s.e. / Monte Carlo sd of tau-hat of REG-L for four s.e. estimators (iid, HC0, CR1 with the design clusters, block bootstrap) over the 36 held-out cells of each design: median and min--max.
Uncertainty: the Spearman interval is the cluster bootstrap over the 36 groups of h9z_summary; cells carry no own interval (rel_reduction has no s.e. column)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.stats import spearmanr
from figlib import *

apply_style()
E = table("h9z_effects"); E = E[E.est == "L"].copy()
assert len(E) == 108 and (E.bias_bern.abs() > 0.1).all() and E.tier.eq("heldout").all()
SM = table("h9z_summary")
sp = SM[(SM.part == "H1_pooled_spearman") & (SM.est == "L") & (SM["subset"] == "all graphs")].value.iloc[0]
ci = SM[(SM.part == "H1_pooled_spearman_ci") & (SM.est == "L")].extra.iloc[0]
assert abs(spearmanr(E.rho_corner, E.rel_reduction)[0] - sp) < 1e-6 and ci.startswith("95% [0.54, 0.79]"), ci
Dv = table("corner_dev"); Dv = Dv[(Dv.est == "L") & Dv.use_bias]
assert len(Dv) == 346
sp_dev = spearmanr(Dv.rho_corner, Dv.rel_reduction)[0]
print("held-out Spearman %.3f (%s); development Spearman %.3f on %d cells" % (sp, ci, sp_dev, len(Dv)))

DES = {"cbern": ("uniform wide", ORANGE), "ctwo": ("two-point wide", PINK), "gcr": ("GCR", GREEN)}
GR = [("ego", "ego", "o"), ("er:n=4000,d=10", "ER", "s"), ("sbm:n=4000,k=50,d=16,r=20", "SBM $r$=20", "^"), ("sbm:n=4000,k=50,d=16,r=60", "SBM $r$=60", "D"),
      ("sbm:n=4000,k=80,d=16,r=60", "SBM $r$=60 ($k$=80)", "v"), ("sbm:n=4000,k=50,d=16,r=150", "SBM $r$=150", "P")]
assert set(E.graph) == {g for g, _, _ in GR}
SMALLK = E.groupby("graph").K_design.first() < 20
assert sorted(SMALLK[SMALLK].index) == sorted(["ego", "er:n=4000,d=10", "sbm:n=4000,k=50,d=16,r=20"])

fig = new_fig(2.95)
gs = fig.add_gridspec(3, 3, width_ratios=[1.2, 1.1, 1.1], height_ratios=[0.075, 0.075, 1])
# ---------------- (a)
ax = fig.add_subplot(gs[2, 0])
ax.plot(Dv.rho_corner, Dv.rel_reduction, ls="none", marker="o", ms=2.0, mfc="#c8c8c8", mec="none", zorder=1)
ax.axhline(0, color=BLACK, lw=0.5, zorder=1)
for g, lab, m in GR:
    for des, (dl, col) in DES.items():
        d = E[(E.graph == g) & (E.des == des)]
        ax.plot(d.rho_corner, d.rel_reduction, ls="none", marker=m, ms=3.3 if m != "P" else 3.8, mfc=col, mec=BLACK, mew=0.3, alpha=0.95, zorder=3)
ax.set_xscale("log"); ax.set_xlim(0.008, 1.2); ax.set_ylim(-0.7, 1.05)
ax.set_xticks([0.01, 0.1, 1]); ax.set_xticklabels(["0.01", "0.1", "1"]); ax.minorticks_off()
ax.set_xlabel(r"corner mass $\rho$ of the design"); ax.set_ylabel(r"reduction of $|$bias$|$ vs Bernoulli")
ax.text(0.98, 0.02, "Spearman, held-out: %.2f\n95%% CI [%s]\ngrey, development,\nnot a test: %.2f" % (sp, ci[5:].strip("[]").replace("0.", "."), sp_dev), transform=ax.transAxes,
        ha="right", va="bottom", fontsize=MIN_PT, linespacing=0.95)
panel_label(ax, "(a)", x=0.0, y=1.0)

# ---------------- (b)
ax2 = fig.add_subplot(gs[2, 1])
OFF = {"cbern": -0.014, "ctwo": 0.0, "gcr": 0.014}
for g, lab, m in GR:
    for des, (dl, col) in DES.items():
        d = E[(E.graph == g) & (E.des == des)]
        small = bool(SMALLK[g])
        ax2.plot(d.purity + OFF[des], d.rmse_ratio, ls="none", marker=m, ms=3.3 if m != "P" else 3.8, mfc="white" if small else col, mec=col if small else BLACK,
                 mew=0.8 if small else 0.3, zorder=3)
ax2.axhline(1, color=BLACK, lw=0.7, zorder=1)
ax2.set_yscale("log"); ax2.set_ylim(0.025, 3.0); ax2.set_xlim(0.36, 1.0)
ax2.set_yticks([0.03, 0.1, 0.3, 1]); ax2.set_yticklabels(["0.03", "0.1", "0.3", "1"]); ax2.minorticks_off()
ax2.set_xlabel("purity of the clusters"); ax2.set_ylabel("RMSE ratio to Bernoulli")
panel_label(ax2, "(b)", x=0.0, y=1.0)

# ---------------- (c)
Z = table("h9z_se")
assert len(Z) == 144 and Z.groupby("des").size().eq(36).all()
SE = [("iid", "iid"), ("hc", "HC0"), ("cr", "CR1"), ("boot", "boot")]
D4 = [("bern", "Bernoulli", BLACK), ("cbern", *DES["cbern"]), ("ctwo", *DES["ctwo"]), ("gcr", *DES["gcr"])]
ax3 = fig.add_subplot(gs[2, 2])
ax3.axhline(1, color=BLACK, lw=0.7, zorder=1)
for k, (c, lab) in enumerate(SE):
    for j, (des, dl, col) in enumerate(D4):
        v = Z[Z.des == des]["ratio_%s_L" % c]
        xk = k + (j - 1.5) * 0.17
        ax3.plot([xk, xk], [v.min(), v.max()], color=col, lw=0.9, zorder=2)
        ax3.plot([xk], [v.median()], ls="none", marker="o", ms=3.3, mfc=col, mec=BLACK if col != BLACK else "white", mew=0.4, zorder=3)
ax3.set_yscale("log"); ax3.set_ylim(0.05, 400); ax3.set_xlim(-0.5, 3.5)
ax3.set_yticks([0.1, 1, 10, 100]); ax3.set_yticklabels(["0.1", "1", "10", "100"]); ax3.minorticks_off()
ax3.set_xticks(range(4)); ax3.set_xticklabels([l for _, l in SE]); ax3.tick_params(axis="x", length=0)
ax3.set_xlabel("s.e. estimator"); ax3.set_ylabel(r"s.e. / Monte Carlo sd")
panel_label(ax3, "(c)", x=0.0, y=1.0)

# legends
def strip(r, c0, c1):
    a = fig.add_subplot(gs[r, c0:c1]); a.axis("off"); return a
def mk(m, ms, fc, ec, **kw):
    return Line2D([], [], ls="none", marker=m, ms=ms, mfc=fc, mec=ec, mew=0.5, **kw)
strip(0, 0, 3).legend(handles=[mk("o", 3.8, c, BLACK, label=l) for _, l, c in D4[1:]] + [mk("o", 3.8, BLACK, "white", label="Bernoulli (c)"),
                      mk("o", 3.8, "white", GREY, label="hollow: $K\\leq16$ (b)")],
                      loc="center left", ncol=5, columnspacing=0.6, handletextpad=0.1, borderaxespad=0.0)
strip(1, 0, 3).legend(handles=[mk(m, 3.4 if m != "P" else 3.9, "white", BLACK, label=l) for _, l, m in GR], loc="center left", ncol=6, columnspacing=0.6, handletextpad=0.1, borderaxespad=0.0)
save(fig, "fig7_lever", max_h_in=3.0)
