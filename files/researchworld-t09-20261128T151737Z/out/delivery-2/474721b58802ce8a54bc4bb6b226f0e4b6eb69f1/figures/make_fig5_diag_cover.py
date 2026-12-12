"""Fig. 5 (claims C6, C7): the pre-declared extrapolation-validation score (EV) does not track the bias; interval coverage vs bias/sd.
(a) diag_units.csv (one point per cell x graph draw, 576): x = true |bias| / sd(y), y = EV / sd(y), log axes; in-model responses (blue) vs
    failure mechanisms (vermilion: count feature, threshold, 2-hop); dotted lines = the pre-declared flag (EV > 0.1 sd(y)) and the event
    (|bias| > 0.1 sd(y)). Spearman and AUC (t = 0.1) from diag_eval.csv for EV and the leverage baseline sqrt(L); the post hoc signed
    estimate (diag_posthoc.csv) is quoted and labelled post hoc.
(b) coverage.csv (135 cells): coverage of tau vs regime bias/sd, for the standard HC sandwich interval, the block-bootstrap percentile
    interval and the bias-aware interval with the declared (oracle) curvature bound M and with the estimated bound; 95% line.
(c) the same cells: width relative to the HC interval.
Regime x = |bias_pred| / (width_HC / 3.92): coverage.csv has no sd column, so the sampling sd is derived from the mean HC width (normal 95% interval);
bias_pred is the exact/Monte-Carlo projection bias of REG-L. Cells with |bias| < 0.01 sd are drawn at 0.01."""
from figlib import *

apply_style()
u = table("diag_units"); ev = table("diag_eval"); ph = table("diag_posthoc"); cov = table("coverage")
XMIN = 1e-2

fig = new_fig(2.35)
gs = fig.add_gridspec(2, 3, width_ratios=[1.4, 1, 1], height_ratios=[0.17, 1])

# ---- (a)
ax = fig.add_subplot(gs[:, 0])
u["x"] = np.maximum(u.abs_bias / u.sdy, XMIN); u["y"] = u.ev / u.sdy
ax.axvline(0.1, color=GREY, lw=0.6, ls=":", zorder=1); ax.axhline(0.1, color=GREY, lw=0.6, ls=":", zorder=1)
rng = np.random.default_rng(0)
u["xj"] = u.x * np.exp(rng.normal(0, 0.04, len(u)))     # jitter of 4% so the cells at |bias| = 0 (linear response) do not overprint
sty = [("in-model", u.in_model, BLUE, "o"), ("fail: count", (~u.in_model) & (u.mech == "cnt"), VERMILION, "s"),
       ("fail: threshold", (~u.in_model) & (u.mech == "thresh"), VERMILION, "^"), ("fail: 2-hop", (~u.in_model) & (u.mech == "w2"), VERMILION, "x")]
for lab, m, col, mk in sty:
    d = u[m]
    ax.scatter(d.xj, d.y, s=7 if mk != "x" else 9, marker=mk, color=col, alpha=0.55, lw=0.5 if mk == "x" else 0, label=lab, zorder=3,
               facecolors=col if mk != "x" else None)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.007, 3); ax.set_ylim(0.012, 4000)
ax.set_xlabel(r"true $|$bias$|/\mathrm{sd}(y)$")
ax.set_xticks([0.01, 0.1, 1]); ax.set_xticklabels(["$\\leq$.01", ".1", "1"]); ax.minorticks_off()
ax.set_yticks([0.1, 1, 10, 100]); ax.set_yticklabels([".1", "1", "10", "100"]); ax.set_ylabel(r"EV score$/\mathrm{sd}(y)$")
def stat(pop, score):
    r = ev[(ev["pop"] == pop) & (ev.fam == "all") & (ev.score == score) & (ev.t == 0.1)].iloc[0]
    return r.spearman, r.auc
ri, ai = stat("in_model", "ev"); rf, af = stat("failure", "ev"); rl, al = stat("in_model", "sqrtL"); rlf, alf = stat("failure", "sqrtL")
pm = ph.set_index("pop")
f = lambda v: ("%.2f" % v).replace("-", "\u2212")
txt = ("$\\rho$ with true $|$bias$|$: in-model / failure\n"
       "EV: %s / %s (AUC %s / %s)\n" % (f(ri), f(rf), f(ai)[1:], f(af)[1:]) +
       "$\\sqrt{L}$: %s / %s (AUC %s / %s)\n" % (f(rl), f(rlf), f(al)[1:], f(alf)[1:]) +
       "post hoc signed EV: %s / %s" % (f(pm.loc["in_model", "sp_signed"]), f(pm.loc["failure", "sp_signed"])))
ax.text(0.02, 0.98, txt, transform=ax.transAxes, fontsize=MIN_PT, va="top", ha="left", linespacing=1.45,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.8))
ax.legend(loc="lower center", ncol=2, columnspacing=0.6, handletextpad=0.1, borderaxespad=0.1, labelspacing=0.15, scatterpoints=1, markerscale=1.0)
panel_label(ax, "(a)", x=0.0, y=1.0)

# ---- (b), (c)
w = cov.pivot(index="cell", columns="interval", values="width")
meta = cov[cov.interval == "L_hc"].set_index("cell")
x = np.maximum(meta.bias_pred.abs() / (w.L_hc / 3.92), XMIN)
INT = [("L_hc", "standard (HC)", GREY, "v", 0.0), ("L_boot_pct", "block bootstrap", PINK, "P", 0.0),
       ("L_bias_aware_est", "bias-aware, est. $M$", SKY, "D", 0.0), ("L_bias_aware_declared", "bias-aware, declared $M$", GREEN, "o", 0.0)]
axb = fig.add_subplot(gs[1, 1]); axc = fig.add_subplot(gs[1, 2]); axl = fig.add_subplot(gs[0, 1:]); axl.axis("off")
rng = np.random.default_rng(1)
for key, lab, col, mk, _ in INT:
    c = cov[cov.interval == key].set_index("cell").coverage.reindex(meta.index)
    xj = x * np.exp(rng.normal(0, 0.04, len(x)))
    axb.scatter(xj, c, s=6, marker=mk, color=col, alpha=0.7, lw=0, label=lab, zorder=3)
    axc.scatter(xj, (w[key] / w.L_hc).reindex(meta.index), s=6, marker=mk, color=col, alpha=0.7, lw=0, zorder=3)
axb.axhline(0.95, color=BLACK, lw=0.6, zorder=1)
axc.axhline(1.0, color=BLACK, lw=0.6, zorder=1)
for a in (axb, axc):
    a.set_xscale("log"); a.set_xlim(0.007, 25); a.axvline(1.0, color=GREY, lw=0.6, ls=":", zorder=1)
    a.set_xlabel(r"regime: $|$bias$|/\mathrm{sd}$")
    a.set_xticks([0.01, 0.1, 1, 10]); a.set_xticklabels(["$\\leq$.01", ".1", "1", "10"])
axb.set_ylim(-0.03, 1.05); axb.set_ylabel("coverage of $\\tau$"); axb.set_yticks([0, 0.25, 0.5, 0.75, 0.95]); axb.set_yticklabels(["0", ".25", ".5", ".75", ".95"])
axc.set_yscale("log"); axc.set_ylim(0.6, 60); axc.set_ylabel("width / HC width")
axc.set_yticks([1, 3, 10, 30]); axc.set_yticklabels(["1", "3", "10", "30"]); axc.minorticks_off(); axb.minorticks_off()
hh, ll = axb.get_legend_handles_labels()
axl.legend(hh, ll, loc="center", ncol=2, handletextpad=0.1, columnspacing=1.0, borderaxespad=0.0, labelspacing=0.15, markerscale=1.3)
panel_label(axb, "(b)", x=0.0, y=1.0); panel_label(axc, "(c)", x=0.0, y=1.0)
save(fig, "fig5_diag_cover", max_h_in=2.4)
