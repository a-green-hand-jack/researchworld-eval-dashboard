"""Appendix figure (claim C8, mixed-p / staggered designs): does averaging over p remove the tangent bias, at matched measurements?
Input: results/tables/tangent_summary.csv (ER n = 4000, sigma = 0.5, concave response, T = 11 periods; `measurements` = number of measured
periods per unit: 1 for the single period, 10 for the others). Designs: one period at p = 0.5 (1 measurement); the same p = 0.5 repeated
(10); p varied over a grid with interior points only (10); staggered rollout (10).
(a) RMSE relative to REG-L pooled over repeated p = 0.5 with the same number of measurements (`ratio_rep`), d = 8; (b) the same, d = 32;
(c) signed bias of the estimator, d = 8 (the target tau = 1; bias 0 = unbiased).
Estimators: REG-L pooled over periods (the declared H9 estimator), REG-O (oracle curvature, reference), and two POST HOC estimators from the
`tangent2` suite: mean of per-period REG-L estimates (TAN) and the trapezoid-weighted version (TANs; carries a built-in end-interval bias).
Ratio < 1: lower RMSE than repeated Bernoulli at the same measurement cost."""
from figlib import *
from matplotlib.lines import Line2D

apply_style()
t = table("tangent_summary")
T_ = 11
DES = [("bern_one", "one\nperiod"), ("bern_rep", "repeat\n$p$=.5"), ("bern_pvar", "$p$-grid\ninterior"), ("stag", "stagger\nrollout")]
ESTS = [("L", "REG-L, pooled (declared)", BLUE, "o", False), ("O", "REG-O (oracle curvature)", GREEN, "D", False),
        ("TAN", "per-period mean (post hoc)", VERMILION, "s", True), ("TANs", "trapezoid (post hoc)", GREY, "v", True)]


def sel(d, r="conc", sig=0.5):
    x = t[(t.d == d) & (t.rname == r) & (t.sig == sig) & ((t["T"] == T_) | (t.design == "bern_one"))]
    return x


def panel(ax, d, col, ylog, ref):
    x = sel(d)
    for k, (key, *_) in enumerate(DES):
        pass
    for j, (e, lab, c, mk, hollow) in enumerate(ESTS):
        xs, ys = [], []
        for k, (des, _) in enumerate(DES):
            r = x[(x.design == des) & (x.est == e)]
            if len(r) == 0:
                continue
            xs.append(k + (j - 1.5) * 0.14); ys.append(r.iloc[0][col])
        ax.plot(xs, ys, ls="none", marker=mk, ms=4.0, mfc="white" if hollow else c, mec=c, mew=0.9, zorder=3, label=lab)
    ax.axhline(ref, color=BLACK, lw=0.6, zorder=1)
    ax.set_xticks(range(len(DES))); ax.set_xticklabels([l for _, l in DES])
    ax.set_xlim(-0.55, len(DES) - 0.45)
    if ylog:
        ax.set_yscale("log"); ax.minorticks_off()


fig = new_fig(2.4)
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1])
a = fig.add_subplot(gs[0, 0]); b = fig.add_subplot(gs[0, 1]); c = fig.add_subplot(gs[0, 2])
panel(a, 8, "ratio_rep", True, 1.0); panel(b, 32, "ratio_rep", True, 1.0); panel(c, 8, "bias", False, 0.0)
for ax in (a, b):
    ax.set_ylim(0.03, 12); ax.set_yticks([0.1, 0.3, 1, 3, 10]); ax.set_yticklabels(["0.1", "0.3", "1", "3", "10"])
b.sharey(a); plt.setp(b.get_yticklabels(), visible=False)
a.set_ylabel("RMSE ratio, matched measurements"); c.set_ylabel(r"signed bias ($\tau=1$)")
a.set_title("$d=8$", pad=2); b.set_title("$d=32$", pad=2); c.set_title("$d=8$", pad=2)
for ax, s in zip((a, b, c), "abc"):
    panel_label(ax, "(%s)" % s, x=0.0, y=1.0)
h, l = a.get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncol=4, handlelength=1.0, columnspacing=0.8, handletextpad=0.2)
save(fig, "figA_tangent", max_h_in=2.4)
