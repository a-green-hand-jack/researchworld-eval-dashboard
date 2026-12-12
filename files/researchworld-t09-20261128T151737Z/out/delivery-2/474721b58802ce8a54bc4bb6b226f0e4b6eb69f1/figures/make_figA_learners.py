"""Appendix figure (claim C9, flexible learners and feature selection): RMSE relative to REG-L (paired, same assignments) for the estimators of the learners suite.
Input: results/tables/h3_learners.csv (30 cells = 3 graph families (ER, BA, SBM; n = 2000) x 5 responses (lin, conc, conv, thresh, conc_w2) x sigma in {0.5, 1}; 200 replicates per cell,
pooled learners + learners2). One point per cell, colour = response (the threshold cells are where the learners and REG-O win); the horizontal bar is the median over cells. Ratio < 1: better than REG-L.
Paired 95% bootstrap CIs per cell are in the table (median upper/lower ratio 1.03-1.47) and are not drawn, to keep the 30 points per estimator readable.
REG-Q is a reference (it has the same bias as REG-L)."""
from figlib import *

apply_style()
h = table("h3_learners")
ORDER = [("DM", "DM"), ("Q", "REG-Q"), ("O", "REG-O"), ("GBM", "GBM"), ("RF", "RF"), ("GCN1", "GCN-1"), ("GCN2", "GCN-2"),
         ("SEL_bic", "sel. BIC"), ("SEL_aic", "sel. AIC"), ("SEL_lasso", "sel. lasso"), ("SEL_bic_split", "BIC split"), ("SEL_lasso_split", "lasso split")]
GR = {"lin": (GREY, "o", "linear"), "conc": (BLUE, "s", "concave"), "conv": (ORANGE, "D", "convex"), "thresh": (VERMILION, "^", "threshold"), "conc_w2": (GREEN, "v", "concave + 2-hop")}
h["resp"] = h.cell.str.split(".").str[2]
rng = np.random.default_rng(0)

fig = new_fig(2.15)
ax = fig.add_subplot(1, 1, 1)
ax.axhline(1.0, color=BLACK, lw=0.6, zorder=1)
for i, (e, lab) in enumerate(ORDER):
    x = h[h.est == e]
    for resp, (col, mk, rl) in GR.items():
        y = x[x.resp == resp]
        ax.plot(i + rng.uniform(-0.22, 0.22, len(y)), y.ratio, ls="none", marker=mk, ms=3.0, mfc=col, mec="none", alpha=0.75, zorder=3,
                label=rl if i == 0 else None)
    m = x.ratio.median()
    ax.plot([i - 0.33, i + 0.33], [m, m], color=BLACK, lw=1.3, zorder=4, solid_capstyle="butt")
ax.set_yscale("log"); ax.set_ylim(0.04, 22); ax.minorticks_off()
ax.set_yticks([0.1, 0.3, 1, 3, 10]); ax.set_yticklabels(["0.1", "0.3", "1", "3", "10"])
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels([l for _, l in ORDER], rotation=30, ha="right", rotation_mode="anchor")
ax.set_xlim(-0.6, len(ORDER) - 0.4); ax.set_ylabel("RMSE ratio to REG-L")
ax.legend(loc="upper right", ncol=5, handletextpad=0.1, columnspacing=0.8, borderaxespad=0.1)
save(fig, "figA_learners", max_h_in=2.4)
