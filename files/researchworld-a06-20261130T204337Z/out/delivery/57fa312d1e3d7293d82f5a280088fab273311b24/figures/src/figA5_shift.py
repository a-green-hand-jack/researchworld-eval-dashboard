"""Appendix Fig. A5: the gap when the reported score and the use differ in subject mix (shift), real matrix, confirmation part.

Reads: results/shift.csv (experiment-repo; search on n items of one MMLU-Pro category group, truth on the remaining items of the SAME
group (`kind == same`, no shift) or on all items of the OTHER group (`kind == shift`); direction STEM->rest or rest->STEM; K = 20
here; confirmation configurations and items; 400 replicates per cell). G_mean is in accuracy fractions; the line is the mean over the
sub-grids (pools) of the K = 20 cells, the band the range over pools. One panel per direction; the group sizes (STEM 521, rest 1079 items on the confirmation part) are in the file (`n_source`, `n_target`).
Writes: the PDF named by the second argument.
Usage: figA5_shift.py SHIFT.csv OUT.pdf
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

SEARCH = [("random", "random search", style.OI["vermillion"], "o"), ("sh", "successive halving", style.OI["blue"], "s")]
K = 20


def main(src, out):
    style.setup()
    d = pd.read_csv(src)
    d = d[(d.split == "confirm") & (d.K == K)]
    dirs = sorted(d.direction.unique())
    fig, axes = plt.subplots(1, len(dirs), figsize=style.fig_size(1.0, 0.36), sharey=True, gridspec_kw=dict(wspace=0.08))
    npool = int(d.pool.nunique())
    for ax, di in zip(axes, dirs):
        for s, lab, col, mk in SEARCH:
            for kind, ls, fill, ml in [("same", "-", True, ""), ("shift", "--", False, "")]:
                x = d[(d.direction == di) & (d.search == s) & (d.kind == kind)].assign(G=lambda t: t.G_mean * 100)
                g = x.groupby("n").G
                ns = np.array(sorted(x.n.unique()))
                ax.plot(ns, g.mean().loc[ns], color=col, ls=ls, marker=mk, mfc=col if fill else "none", ms=4)
                if fill:
                    ax.fill_between(ns, g.min().loc[ns], g.max().loc[ns], color=col, alpha=0.15, lw=0)
        ax.set_xscale("log"); ax.minorticks_off()
        ax.set_xticks([50, 100, 200]); ax.set_xticklabels(["50", "100", "200"])
        ax.set_xlabel("search-set size $n$ (items)")
        n_src = int(d[d.direction == di].n_source.iloc[0]); n_tgt = int(d[d.direction == di].n_target.iloc[0])
        src_g, tgt_g = di.split("->")
        ax.set_title(f"search on {src_g}, truth on {tgt_g}", loc="left", fontsize=style.MIN_FONT_PT)
        ax.axhline(0, color=style.GREY, lw=0.5)
    axes[0].set_ylabel("gap $G$ (accuracy points)")
    h = [plt.Line2D([], [], color=c, marker=m, ls="-", ms=4, label=l) for _, l, c, m in SEARCH]
    h += [plt.Line2D([], [], color="#444", ls="-", marker="o", ms=4, label="no shift: same group"),
          plt.Line2D([], [], color="#444", ls="--", marker="o", mfc="none", ms=4, label="shift: other group")]
    fig.legend(handles=h, frameon=False, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.17), columnspacing=1.0, handletextpad=0.3,
               fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
