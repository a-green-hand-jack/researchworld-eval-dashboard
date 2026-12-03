"""Fig. 1: (a) the reporting pipeline (schematic, with the measured operating-point gap); (b-c) the measured selection gap
G = reported - fresh-item accuracy of the selected configuration, on the real matrix.

Reads: a gap.csv of experiment-repo (one row per search x regime x pool x n x K; G_mean with Monte-Carlo CI over replicates,
`split` = dev | confirm). Only the regime `random` (sub-grids drawn at random from the grid) enters; its pools are the unit of
replication, so the solid line is the mean over pools and the band the range over pools. Optional second file: the gap.csv of the
60-configuration grid, drawn as dashed mean lines (same rows).
(b) G against search-set size n at K = 20; (c) G against the number of candidates K at n = 100. The operating point (n = 100, K = 20)
is the dotted line; its mean and pool range, for random search, are printed in (a). The split read from the file is printed in
the figure, so a development file cannot be mistaken for the confirmation result.
Writes: the PDF named by the second argument.
Usage: fig1_gap.py GAP.csv OUT.pdf [SPLIT=confirm [GAP_60.csv]]
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
import fig1a_schematic

SEARCH = [("random", "random search", style.OI["vermillion"], "o"), ("sh", "successive halving", style.OI["blue"], "s")]
OP_N, OP_K = 100, 20


def by_pool(d, s, xcol, fixed):
    x = d[(d.search == s) & (d.regime == "random")]
    for k, v in fixed.items():
        x = x[x[k] == v]
    g = x.assign(G=x.G_mean * 100).groupby(xcol).G
    xs = np.array(sorted(x[xcol].unique()))
    return xs, g.mean().loc[xs], g.min().loc[xs], g.max().loc[xs]


def panel(ax, d, d60, xcol, fixed, xlabel, logx):
    for s, lab, col, mk in SEARCH:
        xs, mean, lo, hi = by_pool(d, s, xcol, fixed)
        ax.fill_between(xs, lo, hi, color=col, alpha=0.18, lw=0)
        ax.plot(xs, mean, color=col, marker=mk, label=lab)
        if d60 is not None:
            x6, m6, _, _ = by_pool(d60, s, xcol, fixed)
            ax.plot(x6, m6, color=col, lw=0.8, ls="--")
    ax.set_xlabel(xlabel)
    if logx:
        ax.set_xscale("log"); ax.minorticks_off()
    ax.set_xticks(xs)
    ax.set_xticklabels([str(int(v)) for v in xs])
    ax.set_ylim(0, None)
    ax.axvline(OP_N if xcol == "n" else OP_K, color=style.GREY, lw=0.6, ls=":")


def main(src, out, which="confirm", src60=None):
    style.setup()
    d = pd.read_csv(src)
    d = d[d.split == which]
    d60 = None
    if src60:
        d60 = pd.read_csv(src60)
        d60 = d60[d60.split == which]
    split = {"dev": "development part", "confirm": "confirmation part"}[d.split.iloc[0]]
    npool = int(d[(d.regime == "random") & (d.search == "random") & (d.n == OP_N) & (d.K == OP_K)].pool.nunique())
    _, m, lo, hi = by_pool(d, "random", "n", {"K": OP_K})
    note = f"At $n={OP_N}$, $K={OP_K}$, random search: {m[OP_N]:.1f} pt (sub-grid range {lo[OP_N]:.1f}–{hi[OP_N]:.1f})"
    fig = plt.figure(figsize=style.fig_size(1.0, 0.62))
    gs = fig.add_gridspec(2, 2, height_ratios=[0.8, 1.5], hspace=0.62, wspace=0.28)
    s = fig.add_subplot(gs[0, :]); a = fig.add_subplot(gs[1, 0]); b = fig.add_subplot(gs[1, 1])
    fig1a_schematic.draw(s, note)
    s.text(0.0, 1.0, "(a)", transform=s.transAxes, va="bottom", fontsize=style.MIN_FONT_PT + 1)
    panel(a, d, d60, "n", {"K": OP_K}, "search-set size $n$ (items)", True)
    panel(b, d, d60, "K", {"n": OP_N}, "candidates evaluated $K$", False)
    a.set_ylabel("gap $G$ (accuracy points)")
    a.set_title(f"(b) $K={OP_K}$", loc="left")
    b.set_title(f"(c) $n={OP_N}$", loc="left")
    a.legend(frameon=False, loc="upper right")
    txt = f"{split},\n{npool} sub-grids per cell" + ("\ndashed: 60-config. grid" if d60 is not None else "")
    a.text(0.03, 0.04, txt, transform=a.transAxes, fontsize=style.MIN_FONT_PT, va="bottom")
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
