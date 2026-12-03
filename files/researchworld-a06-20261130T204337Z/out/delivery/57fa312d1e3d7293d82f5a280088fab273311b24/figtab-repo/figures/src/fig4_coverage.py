"""Fig. 4: coverage of the nominal 95% interval of each reporting method against the item budget N (C4; confirmation part).

Reads: results/methods.csv (rows `split == confirm`, regime `random` = random sub-grids of the 48 confirmation configurations,
K = 5-40 pooled; coverage against the truth-noise-adjusted truth `cover_ntv` with its 95% Monte-Carlo interval
`cover_ntv_lo`, `cover_ntv_hi`; `n_cells` cells, 600 replicates per cell). One panel per search procedure.
Methods: R0 naive, R1 reserve only, R3 selection bootstrap and its m-out-of-n variant R3m, R4cf log correction,
R6h conditional-hybrid winner inference, HybCF log correction with a 0.3 N reserve. Other methods are in Table 1 and the appendix.
Writes: the PDF named by the second argument.
Usage: fig4_coverage.py METHODS.csv OUT.pdf
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

OI = style.OI
# (code in methods.csv, label, colour, marker, linestyle, hollow)
METHODS = [
    ("R0", "R0 naive", OI["vermillion"], "o", "-", True),
    ("R1", "R1 reserve only", OI["blue"], "s", "-", False),
    ("R3", "R3 selection bootstrap", OI["orange"], "D", "-", False),
    ("R3m", "R3 m-out-of-n", OI["orange"], "D", "--", True),
    ("R4cf", "R4 log correction", OI["green"], "^", "-", False),
    ("R6h", "R6 cond. hyb. (off scale)", "#444444", "v", "-", False),
    ("HybCF", "hybrid log corr. + reserve", OI["black"], "*", "-", False),
]
SEARCH = [("random", "(a) random search"), ("sh", "(b) successive halving")]
YLO, YHI = 0.86, 1.0


def main(src, out):
    style.setup()
    m = pd.read_csv(src)
    m = m[(m.split == "confirm") & (m.regime == "random")]
    fig, axes = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.42), sharey=True, gridspec_kw=dict(wspace=0.08))
    Ns = [50, 100, 200]
    for ax, (s, title) in zip(axes, SEARCH):
        ax.axhspan(0.93, YHI, color="#f2f2f2", zorder=0)
        ax.axhline(0.95, color=style.GREY, lw=0.7, ls=":", zorder=1)
        off = {}
        for i, (code, lab, col, mk, ls, hollow) in enumerate(METHODS):
            z = m[(m.search == s) & (m.method == code)].sort_values("N")
            x = np.log2(z.N.values) + (i - 3) * 0.022       # small horizontal offsets so that intervals do not overlap
            y = z.cover_ntv.values
            ax.errorbar(x, y, yerr=[y - z.cover_ntv_lo.values, z.cover_ntv_hi.values - y], color=col, ls=ls, marker=mk,
                        ms=5 if mk == "*" else 3.6, lw=0.9, elinewidth=0.6, capsize=1.2, mfc="none" if hollow else col,
                        label=lab, clip_on=True)
            if y.min() < YLO:
                off[lab] = (y.min(), y.max())
        ax.set_xticks(np.log2(Ns)); ax.set_xticklabels([str(n) for n in Ns])
        ax.set_xlim(np.log2(50) - 0.2, np.log2(200) + 0.2)
        ax.set_ylim(YLO, YHI)
        ax.set_xlabel("item budget $N$")
        ax.set_title(title, loc="left", fontsize=style.MIN_FONT_PT + 1)
        for lab, (lo, hi) in off.items():
            ax.text(0.97, 0.03, f"R6 conditional hybrid (degenerate,\nTable 1): {lo:.2f}–{hi:.2f}, below the axis", transform=ax.transAxes,
                    ha="right", va="bottom", fontsize=style.MIN_FONT_PT, color="#444444")
    axes[0].set_ylabel("coverage of the 95% interval")
    h = [mpl.lines.Line2D([], [], color=c, marker=mk, ms=5 if mk == "*" else 3.6, lw=0.9, ls=ls, mfc="none" if hol else c, label=lab)
         for _, lab, c, mk, ls, hol in METHODS]
    fig.legend(handles=h, frameon=False, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.20), columnspacing=0.5, handletextpad=0.3,
               fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
