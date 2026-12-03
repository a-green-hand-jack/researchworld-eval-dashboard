"""Fig. 4 (claims C2, C3): paired price ratios between rules (forest plot), one panel per board.

usage: make_fig4.py --results DIR --out DIR [--B 10] [--metric depth|breadth] [--name fig4_pairs]
                    [--pairs mean:median,...]

Row = rule pair (A vs B); x = mean over targets of ln(price_A / price_B), drawn on a ratio scale
(ticks 0.1x, 1x, 10x ...), with the cluster-bootstrap CI computed by analysis (`paired`).
Left of 1x: A is cheaper. `metric`: depth = least total boost, breadth = least number of tasks.
Filled marker = against each rule's own leader; open = against the common incumbent set.
A marker without a bar has too few clusters for a CI in the file (n_clusters = 0 or missing);
its number is a point estimate over the listed targets only.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np

import common
import style

BOARDS = [("helm_mmlu", "HELM, $m=57$"), ("ollb_bench", "OLLB, $m=6$"), ("ollb_sub", "OLLB, $m=39$")]
PAIRS = "mean:median,mean:plurality,mean:copeland,mean:borda,median:plurality,median:copeland".split(",")
INC = {"own": (-0.15, "#0072B2", "o", True), "common": (0.15, "#D55E00", "s", False)}


def factor_ticks(ax):
    lo, hi = ax.get_xlim()
    ks = [k for k in range(-3, 5) if lo <= k * np.log(10) <= hi]
    if len(ks) > 4:
        ks = ks[::2]
    ax.set_xticks([k * np.log(10) for k in ks])
    ax.set_xticklabels([f"{10.0 ** k:g}" for k in ks])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=10.0); ap.add_argument("--metric", default="depth")
    ap.add_argument("--name", default="fig4_pairs"); ap.add_argument("--pairs", default=",".join(PAIRS))
    a = ap.parse_args()
    style.apply()
    df, p = common.load(a.results, "paired")
    df = df[np.isclose(df.B, a.B) & (df.metric == a.metric)]
    pairs = [tuple(s.split(":")) for s in a.pairs.split(",")]
    pairs = [q for q in pairs if ((df.rule_a == q[0]) & (df.rule_b == q[1])).any()]
    fig, axes = plt.subplots(1, 3, figsize=style.size("full", 0.46), sharey=True)
    for ax, (b, title) in zip(axes, BOARDS):
        for i, (ra, rb) in enumerate(pairs):
            for inc, (dy, col, mk, filled) in INC.items():
                g = df[(df.board == b) & (df.rule_a == ra) & (df.rule_b == rb) & (df.incumbent == inc)]
                for _, r in g.iterrows():
                    if np.isnan(r.mean_log_ratio):
                        continue
                    has_ci = not np.isnan(r.ci_lo)
                    ax.errorbar(r.mean_log_ratio, i + dy,
                                xerr=[[r.mean_log_ratio - r.ci_lo], [r.ci_hi - r.mean_log_ratio]] if has_ci else None,
                                color=col, marker=mk, ms=3.5, mfc=col if filled else "white", lw=0.9, capsize=1.2,
                                alpha=1.0 if has_ci else 0.5)
        ax.axvline(0, color="k", lw=0.8)
        ax.set_title(title, loc="left")
        ax.grid(axis="y", alpha=0)
        factor_ticks(ax)
    axes[0].set_yticks(range(len(pairs)))
    axes[0].set_yticklabels([f"{style.RULE_LABEL.get(x, x)} vs {style.RULE_LABEL.get(y, y)}" for x, y in pairs])
    axes[0].invert_yaxis()
    word = {"depth": "total boost", "breadth": "number of tasks"}[a.metric]
    axes[1].set_xlabel(f"{word} needed by A relative to B ($\\times$)")
    handles = [plt.Line2D([], [], color=c, marker=m, mfc=c if f else "white", ls="", label=n)
               for (c, m, f), n in zip([v[1:] for v in INC.values()], ["own leader", "common incumbent set"])]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.55, -0.1))
    relayout = lambda: fig.tight_layout(w_pad=0.6)
    relayout()
    common.save_fig(fig, a.out, a.name, [p], relayout=relayout, note=f"metric={a.metric} B={a.B:g} points (B=100 is the ceiling case)")


if __name__ == "__main__":
    main()
