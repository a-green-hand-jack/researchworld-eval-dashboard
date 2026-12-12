"""(E7, claim C4/recipe): at the same total number of questions n, error of the reported value (a) and quality of the deployed
configuration (b), for holdout, cross-fit and trace-based reports. Source: results/cells_<arm>.csv, search_proc random, alpha 0.10, fixed K.
The two kinds of protocol are marked (solid: post-processing of one trace; dashed: redesign that changes what is searched); never ranked together."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

ARM, POOL, ALPHA, K = "real", "C", 0.10, 32
FILE = f"cells_{ARM}.csv"
SHOW = ["naive", "maxt", "akm_hybrid", "holdout", "crossfit"]


def main():
    style.apply()
    df = read(FILE)
    d = df[(df.pool == POOL) & np.isclose(df.alpha, ALPHA) & (df.search_proc == "random") & (df.K == K)]
    # panel (b) draws one line for every protocol that deploys the full-search winner: check that they do
    w = d[d.protocol.isin(["naive", "maxt", "akm_hybrid", "crossfit"])].pivot_table(index="n", columns="protocol", values="deployed_theta")
    assert np.allclose(w.sub(w["naive"], axis=0).abs().max().max(), 0, atol=1e-9), "protocols deploy different configs: redraw panel (b)"
    hold_frac = float((d[d.protocol == "holdout"].n_search_used / d[d.protocol == "holdout"].n).iloc[0])
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_W, 2.3), layout="constrained")
    plotted = []
    for i, p in enumerate(SHOW):
        g = d[d.protocol == p].sort_values("n")
        if g.empty:
            continue
        ls = "--" if g.kind.iloc[0] == "redesign" else "-"
        kw = dict(color=style.COLORS[i], marker=style.MARKERS[i], ls=ls, ms=3.5, label=PROTO_LABEL[p])
        axs[0].plot(g.n, pts(g.rmse), **kw)
        if p in ("naive", "holdout"):   # every protocol except holdout deploys the full-search winner: one line for them
            axs[1].plot(g.n, pts(g.deployed_theta), **{**kw, "label": None})
        plotted.append(g[["src_row", "protocol", "kind", "n", "K", "rmse", "deployed_theta"]].assign(src_file=FILE))
    for ax in axs:
        ax.set_xscale("log"); ax.set_xticks([50, 100, 200, 400, 800]); ax.set_xticklabels(["50", "100", "200", "400", "800"]); ax.minorticks_off()
        ax.set_xlabel("total questions n (selection and report)")
    axs[0].set_ylabel("RMSE of reported value (points)"); axs[1].set_ylabel("fresh accuracy of deployed config (%)")
    axs[0].legend(loc="upper right", labelspacing=0.2)
    axs[1].text(0.97, 0.05, "upper: winner of the full search\n(all protocols but holdout)\nlower: holdout (selects on {:.0f} %)".format(100 * hold_frac), transform=axs[1].transAxes, ha="right", va="bottom", fontsize=style.MIN_PT)
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)")
    save_figure(fig, "fig_E7_matched", pd.concat(plotted), [FILE])


if __name__ == "__main__":
    main()
