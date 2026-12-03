"""Fig. 4 (claims C2, C3): paired price ratio of each rule against the mean rule, three boards.

usage: make_fig4.py --results DIR --out DIR [--B 100]

Each row is a rule X; the point is the geometric-mean ratio price(X) / price(mean) over
targets (exp of minus `mean_log_ratio` of the pair mean-vs-X), the whisker its cluster-
bootstrap CI from `paired`. Top row: depth (total boost); bottom row: breadth. Ratio < 1
means X is cheaper than the mean. Filled circle: own-leader incumbent; open square: common
top-5 incumbent. Intervals from fewer than 5 clusters are drawn in grey and carry no CI claim.
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

ROWS = ["zmean", "median", "min", "borda", "plurality", "copeland"]
BOARDS = ["helm_mmlu", "ollb_bench", "ollb_sub"]
MIN_CLUSTERS = 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=100.0)
    a = ap.parse_args()
    style.apply()
    pr, p = common.load(a.results, "paired")
    pr = pr[(pr.rule_a == "mean") & np.isclose(pr.B, a.B)]
    fig, axs = style.figure(3.0, 2, 3, sharey=True)
    y = np.arange(len(ROWS))[::-1]
    off = {"own": 0.13, "common": -0.13}
    for i, metric in enumerate(["depth", "breadth"]):
        for j, board in enumerate(BOARDS):
            ax = axs[i, j]
            for inc, mk in (("own", "o"), ("common", "s")):
                for yy, r in zip(y, ROWS):
                    q = pr[(pr.board == board) & (pr.metric == metric) & (pr.incumbent == inc) & (pr.rule_b == r)]
                    if q.empty or q.mean_log_ratio.isna().all():
                        continue
                    q = q.iloc[0]
                    est = np.exp(-q.mean_log_ratio)
                    lo, hi = np.exp(-q.ci_hi), np.exp(-q.ci_lo)
                    thin = not (q.n_clusters >= MIN_CLUSTERS) or np.isnan(lo)
                    col = "#999999" if thin else style.RULE_STYLE[r]["color"]
                    yp = yy + off[inc]
                    if not np.isnan(lo):
                        ax.plot([lo, hi], [yp, yp], color=col, lw=1.0, solid_capstyle="butt")
                    ax.plot(est, yp, marker=mk, color=col, mfc=col if inc == "own" else "white", ms=3.8, ls="none")
            ax.axvline(1, color="k", lw=0.8)
            ax.set_xscale("log")
            ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(subs=(1,) if i == 0 else (1, 2, 5), numticks=8))
            if i == 0:
                ax.set_xlim(right=1.6)
            ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
            ax.set_yticks(y); ax.set_yticklabels([style.RULE_LABEL[r].replace(" (Borda)", "") for r in ROWS])
            if i == 0:
                ax.set_title(style.BOARD_LABEL[board], loc="left", fontsize=style.venue()["min_font_pt"] + 0.5)
            if i == 1:
                ax.set_xlabel("ratio to mean rule")
        axs[i, 0].set_ylabel("total boost" if metric == "depth" else "breadth", labelpad=2)
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], marker="o", color="k", mfc="k", ls="none", label="own leader"),
          Line2D([], [], marker="s", color="k", mfc="white", ls="none", label="common top 5"),
          Line2D([], [], marker="o", color="#999999", ls="-", label="fewer than 5 clusters")]
    fig.legend(handles=hs, loc="outside lower center", ncol=3, columnspacing=1.5)
    common.save_fig(fig, a.out, "fig4_paired", [p],
                    note=f"B={a.B:g} points (100 = no cap); x = exp(-mean_log_ratio) of rule_a=mean vs rule_b; "
                         f"CI endpoints exp(-ci_hi), exp(-ci_lo); grey when n_clusters < {MIN_CLUSTERS}")


if __name__ == "__main__":
    main()
