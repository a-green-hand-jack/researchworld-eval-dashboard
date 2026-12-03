"""Fig. A6 (appendix, claim C8, H9'): what the data-based bias estimate b_hat = REG-Q - REG-L measures.
Input: results/tables/h9_biasse.csv (suite h9, declared tier; Bernoulli(1/2) and cluster-level p with narrow (0.6) and wide (0.9) support; GCR cells are not drawn),
responses conc and thresh (conv and lin are in the table).  bias_true = exact projection bias of REG-L; bhat_mean, bhat_sd = Monte Carlo mean and sd of b_hat over assignments.
(a) bhat_mean (bar = +-1 bhat_sd, the spread of b_hat over assignments, not a s.e. of the mean) against bias_true, y = x dashed.
(b) bhat_sd against support width, one point per cell, bar = median."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from figlib import *

apply_style()
B = table("h9_biasse")
B = B[(B.des.isin(["bern", "cbern"])) & B.rname.isin(["conc", "thresh"])].copy()
B["wcls"] = np.where(B.des == "bern", "Bernoulli", np.where(B.width < 0.75, "narrow", "wide"))
assert set(B.groupby("wcls").width.unique().map(lambda a: tuple(sorted(a)))) == {(0.0,), (0.6,), (0.9,)}
print(B.groupby(["wcls", "rname"]).size().unstack(), "mean of bhat_mean by response:", B.groupby("rname").bhat_mean.mean().round(3).to_dict())
W = [("Bernoulli", "Bernoulli", BLACK, "o"), ("narrow", "narrow", ORANGE, "s"), ("wide", "wide", VERMILION, "^")]
RES = {"conc": ("concave", True), "thresh": ("threshold", False)}

fig = new_fig(2.55)
gs = fig.add_gridspec(2, 2, width_ratios=[1.35, 1.0], height_ratios=[0.09, 1])
ax = fig.add_subplot(gs[1, 0])
lim = np.array([-0.45, 1.45])
ax.plot(lim, lim, color=GREY, lw=0.8, ls="--", zorder=1)
ax.axhline(0, color=GREY, lw=0.4, zorder=1)
for w, lab, col, mk in W:
    for r, (rl, filled) in RES.items():
        d = B[(B.wcls == w) & (B.rname == r)]
        ax.errorbar(d.bias_true, d.bhat_mean, yerr=d.bhat_sd, ls="none", marker=mk, ms=3.2, mfc=col if filled else "white", mec=col, mew=0.7, ecolor=col, elinewidth=0.4,
                    capsize=0, alpha=0.9, zorder=3)
ax.set_xlim(*lim); ax.set_ylim(-0.6, 1.45)
ax.set_xlabel(r"true bias of REG-L (exact projection)"); ax.set_ylabel(r"$\hat b$ = REG-Q $-$ REG-L")
ax.text(0.03, 0.06, "$y=x$", transform=ax.transAxes, fontsize=MIN_PT, color=GREY, ha="left", rotation=0) if False else None
panel_label(ax, "(a)", x=0.0, y=1.0)
ax2 = fig.add_subplot(gs[1, 1])
for k, (w, lab, col, mk) in enumerate(W):
    for j, (r, (rl, filled)) in enumerate(RES.items()):
        d = B[(B.wcls == w) & (B.rname == r)]
        xs = k + (j - 0.5) * 0.3 + (np.arange(len(d)) % 7 - 3) * 0.018
        ax2.plot(xs, d.bhat_sd, ls="none", marker=mk, ms=2.6, mfc=col if filled else "white", mec=col, mew=0.5, alpha=0.8, zorder=3)
        ax2.plot([k + (j - 0.5) * 0.3 - 0.13, k + (j - 0.5) * 0.3 + 0.13], [d.bhat_sd.median()] * 2, color=BLACK, lw=1.0, zorder=4)
ax2.set_xticks(range(3)); ax2.set_xticklabels([w[1] for w in W]); ax2.tick_params(axis="x", length=0)
ax2.set_yscale("log"); ax2.set_ylim(0.0015, 2.0)
ax2.set_xlabel("support width of the design"); ax2.set_ylabel(r"sd of $\hat b$ over assignments")
ax2.set_yticks([0.003, 0.01, 0.03, 0.1, 0.3, 1]); ax2.set_yticklabels(["0.003", "0.01", "0.03", "0.1", "0.3", "1"]); ax2.minorticks_off()
panel_label(ax2, "(b)", x=0.0, y=1.0)
la = fig.add_subplot(gs[0, :]); la.axis("off")
la.legend(handles=[Line2D([], [], ls="none", marker=mk, ms=3.2, mfc=col, mec=col, label=lab) for _, lab, col, mk in W] +
          [Line2D([], [], ls="none", marker="o", ms=3.2, mfc=GREY, mec=GREY, label="concave (filled)"), Line2D([], [], ls="none", marker="o", ms=3.2, mfc="white", mec=GREY, label="threshold (hollow)"),
           Line2D([], [], color=GREY, ls="--", lw=0.8, label="$y=x$")],
          loc="center left", ncol=6, columnspacing=0.7, handletextpad=0.1, borderaxespad=0.0)
save(fig, "figA_biasse", max_h_in=2.7)
