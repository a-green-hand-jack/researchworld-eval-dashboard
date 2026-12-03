"""Main-text figure `fig_bundled` (claim C13, R9) and appendix table `table_bundled_full`: the price of lifting a benchmark as a block.

usage: make_fig_bundled.py --results DIR --out DIR

OLLB m = 39, 30 targets (13 families), the rule applied to all 39 sub-tasks. Price of the best *bundled*
plan (every sub-task of a benchmark raised by the same amount) over the price of the best *free* plan
(any boost per sub-task), same rule, same board, both in benchmark-mean points (`r9b`, columns
`*_realised`; the intervals are exp of the 95% family-cluster interval of the mean log ratio).
B = 20 points is drawn as the primary cap, B = 10 and 100 as light markers. A cap with fewer than five
target families has its interval left out (as in Fig. 3: the interval is not reliable).
"""
import argparse
import os

import matplotlib.pyplot as plt
import numpy as np

import common
import style

ROWS = [("mean", "mean, flat"), ("meanh", "mean, hierarchical"), ("zmean", "z-mean"), ("median", "median"),
        ("min", "min"), ("plurality", "plurality"), ("copeland", "Copeland"), ("borda", "mean rank (Borda)$^\\dagger$")]
CAPS = [(10, "o", "#7f7f7f", "none", -0.22), (20, "o", "#000000", "#000000", 0.0), (100, "s", "#7f7f7f", "none", 0.22)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    style.apply()
    d, p = common.load(a.results, "r9b")
    w, _ = style.size("full")
    fig, ax = plt.subplots(figsize=(w - 0.45, 2.45))
    n = len(ROWS)
    for i, (r, _) in enumerate(ROWS):
        y0 = n - 1 - i
        for B, mk, col, fc, dy in CAPS:
            g = d[(d.rule == r) & (d.B == B)]
            if g.empty or not np.isfinite(g.ratio_realised.iloc[0]):
                continue
            g = g.iloc[0]
            y = y0 + dy
            ok = g.n_clusters >= 5
            if ok and g.ci_hi_realised - g.ci_lo_realised > 1e-6:
                ax.plot([np.exp(g.ci_lo_realised), np.exp(g.ci_hi_realised)], [y, y], color=col, lw=1.1 if B == 20 else 0.8, solid_capstyle="butt")
            ax.plot([g.ratio_realised], [y], marker=mk, color=col, mfc=fc if fc != "none" else "white", ms=4.2 if B == 20 else 3.2, mew=0.8, ls="none")
        g = d[(d.rule == r) & (d.B == 20)]
        if len(g) and np.isfinite(g.n_paired.iloc[0]):
            ax.text(1.02, y0, f"{int(g.n_paired.iloc[0])}", transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=7)
    ax.text(1.02, n - 0.45, "targets", transform=ax.get_yaxis_transform(), ha="left", va="bottom", fontsize=7)
    ax.axvline(1, color="k", lw=0.6)
    ax.set_xscale("log"); ax.set_xlim(0.9, 16)
    ax.set_xticks([1, 2, 5, 10]); ax.set_xticklabels(["1", "2", "5", "10"]); ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_yticks(range(n)); ax.set_yticklabels([lab for _, lab in ROWS][::-1])
    ax.set_ylim(-0.6, n - 0.4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("price of the best bundled plan / price of the best free plan (same rule)")
    h = [plt.Line2D([], [], marker=mk, color=col, mfc=fc if fc != "none" else "white", ls="none", ms=4, label=f"$B={B}$ points" + (" (primary)" if B == 20 else "")) for B, mk, col, fc, _ in CAPS]
    ax.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, handletextpad=0.2, columnspacing=1.2, borderaxespad=0.1)
    common.save_fig(fig, a.out, "fig_bundled", [p],
                    note="ratio_realised and exp(ci_*_realised) of r9b.csv; interval omitted when n_clusters < 5")


if __name__ == "__main__":
    main()
