"""Fig. 4 (claims C2, C3): paired price ratios between rules (forest plot), one panel per board.

usage: make_fig4.py --results DIR --out DIR [--B 100] [--pairs mean:median,...]

Row = rule pair (A vs B). x = geometric-mean price ratio A/B over the targets that both rules can
serve (the exponential of the file's `mean_log_ratio`, natural log), with the 95% cluster-bootstrap
CI of `paired` (clusters: family and incumbent); left of 1 means A is cheaper. Filled marker = each
target against its own leader, open = against the common incumbent set. The number at the right of a
row is the share of targets at which A is cheaper (own leader); a dagger marks a row with fewer than five
clusters, whose CI is not reliable. B = 100 is the run without a per-task cap (every plan feasible), so the
rows compare prices, not feasibility; bars cut by the axis end in a '<' or '>'.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FixedFormatter, NullFormatter

import common
import style

BOARDS = [("helm_mmlu", "HELM"), ("ollb_bench", "OLLB $m{=}6$"), ("ollb_sub", "OLLB $m{=}39$")]
PAIRS = "mean:median,mean:copeland,median:plurality,median:borda,median:min".split(",")
INC = {"own": (-0.15, "#0072B2", "o", True), "common": (0.15, "#D55E00", "s", False)}
XLIM = (np.log(1 / 100), np.log(300))
AXMAX = np.log(4000)     # room at the right for the share column
TICKS = [0.01, 0.1, 1, 10, 100]
TLAB = ["0.01", "0.1", "1", "10", "100"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=100.0); ap.add_argument("--metric", default="depth"); ap.add_argument("--pairs", default=",".join(PAIRS))
    a = ap.parse_args()
    style.apply()
    df, p = common.load(a.results, "paired")
    df = df[np.isclose(df.B, a.B) & (df.metric == a.metric)]
    pairs = [tuple(s.split(":")) for s in a.pairs.split(",")]
    fig, axes = plt.subplots(1, 3, figsize=style.size("full", 0.42), sharey=True, sharex=True)
    for ax, (b, title) in zip(axes, BOARDS):
        for i, (ra, rb) in enumerate(pairs):
            for inc, (dy, col, mk, filled) in INC.items():
                g = df[(df.board == b) & (df.rule_a == ra) & (df.rule_b == rb) & (df.incumbent == inc)]
                for _, r in g.iterrows():
                    if not np.isfinite(r.mean_log_ratio):
                        continue
                    lo = r.ci_lo if np.isfinite(r.ci_lo) else r.mean_log_ratio
                    hi = r.ci_hi if np.isfinite(r.ci_hi) else r.mean_log_ratio
                    ax.plot([max(lo, XLIM[0]), min(hi, XLIM[1])], [i + dy] * 2, color=col, lw=0.9)
                    ax.plot([r.mean_log_ratio], [i + dy], marker=mk, mfc=col if filled else "white", color=col, ms=3.4, ls="none")
                    if lo < XLIM[0]:
                        ax.plot([XLIM[0]], [i + dy], marker="<", color=col, ms=3, ls="none")
                    if hi > XLIM[1]:
                        ax.plot([XLIM[1]], [i + dy], marker=">", color=col, ms=3, ls="none")
                    if inc == "own":
                        dag = "†" if r.n_clusters < 5 else ""
                        ax.text(1.0, 1 - (i + 0.5) / len(pairs), f"{r.share_a_cheaper:.2f}{dag}", transform=ax.transAxes,
                                ha="right", va="center", fontsize=7, color="0.25")
        ax.axvline(0, color="k", lw=0.8)
        ax.set_xlim(XLIM[0], AXMAX)
        ax.xaxis.set_major_locator(FixedLocator(np.log(TICKS)))
        ax.xaxis.set_major_formatter(FixedFormatter(TLAB)); ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_title(title, loc="left", fontsize=7.5)
        ax.set_title("$A{<}B$", loc="right", fontsize=7, color="0.25")
        ax.grid(axis="y", alpha=0)
    axes[0].set_yticks(range(len(pairs)))
    axes[0].set_yticklabels([f"{style.RULE_LABEL.get(x, x).split(' (')[0]} vs {style.RULE_LABEL.get(y, y).split(' (')[0]}" for x, y in pairs])
    axes[0].invert_yaxis(); axes[0].set_ylim(len(pairs) - 0.5, -0.5)
    axes[1].set_xlabel("price ratio A / B (geometric mean; $<1$: A cheaper)")
    handles = [plt.Line2D([], [], color=c, marker=m, mfc=c if f else "white", ls="", label=n)
               for (c, m, f), n in zip([v[1:] for v in INC.values()], ["own leader", "common incumbent set"])]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.55, -0.1))
    fig.tight_layout(w_pad=0.6)
    common.save_fig(fig, a.out, "fig4_paired", [p], note=f"B={a.B}; metric={a.metric}; † = fewer than 5 clusters")


if __name__ == "__main__":
    main()
