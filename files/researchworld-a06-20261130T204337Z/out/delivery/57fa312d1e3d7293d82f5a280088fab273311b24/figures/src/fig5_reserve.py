"""Fig. 5: what a held-out reserve buys at a fixed item budget N (C5; confirmation part, N = 100).

Reads: results/reserve.csv (`split == confirm`, regime `random`, N = 100; reserve fraction `frac` = m / N from 0 to 0.5; coverage
against the truth-noise-adjusted truth `cover_ntv` with its Monte-Carlo interval, interval `width`, `rmse`; `theta_chat_loss` =
accuracy lost because the search saw n = N - m items; its largest absolute value over the drawn rows is printed in the figure).
Columns: coverage, width; rows: random search, successive halving.
Methods: R1 reserve only (needs m > 0), R3 selection bootstrap and R4cf log correction (search on the n = N - m items, the reserve is
unused by them: they show the price of the smaller search set), hybrid log correction + reserve. R0 naive is a single point at frac 0.
Writes: the PDF named by the second argument.
Usage: fig5_reserve.py RESERVE.csv OUT.pdf
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

OI = style.OI
METHODS = [("R1", "R1 reserve only", OI["blue"], "s", "-", False),
           ("R3", "R3 selection bootstrap", OI["orange"], "D", "-", False),
           ("R4cf", "R4 log correction", OI["green"], "^", "-", False),
           ("HybCF", "hybrid log corr. + reserve", OI["black"], "*", "-", False)]
SEARCH = [("random", "random search"), ("sh", "successive halving")]
PANELS = [("cover_ntv", "coverage of the 95% interval", ("cover_ntv_lo", "cover_ntv_hi")),
          ("width", "interval width (pt)", ("width_lo", "width_hi"))]


def main(src, out):
    style.setup()
    r = pd.read_csv(src)
    r = r[(r.split == "confirm") & (r.regime == "random") & (r.N == 100)]
    fig, axes = plt.subplots(2, 2, figsize=style.fig_size(1.0, 0.52), sharex=True, gridspec_kw=dict(wspace=0.28, hspace=0.18))
    for i, (s, stitle) in enumerate(SEARCH):
        for j, (col, lab, ci) in enumerate(PANELS):
            ax = axes[i, j]
            x = r[r.search == s]
            r0 = x[x.method == "R0"]
            if col == "cover_ntv":
                ax.axhspan(0.93, 1.02, color="#f2f2f2", zorder=0); ax.axhline(0.95, color=style.GREY, lw=0.7, ls=":")
            for code, name, c, mk, ls, hol in METHODS:
                z = x[x.method == code].sort_values("frac")
                y = z[col].values
                yerr = None if ci is None else [y - z[ci[0]].values, z[ci[1]].values - y]
                ax.errorbar(z.frac, y, yerr=yerr, color=c, marker=mk, ms=5 if mk == "*" else 3.4, lw=0.9, elinewidth=0.5, capsize=1,
                            mfc=c, ls=ls)
            if col == "width":
                ax.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: f"{v*100:.0f}"))
            ax.scatter(r0.frac, r0[col], marker="o", s=14, facecolors="none", edgecolors=style.OI["vermillion"], lw=0.9, zorder=3,
                       clip_on=False)
            if col == "cover_ntv":
                ax.set_ylim(0.86, 1.0)
            ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5]); ax.set_xticklabels(["0", ".1", ".2", ".3", ".4", ".5"])
            if i == 0:
                ax.set_title(lab, loc="left", fontsize=style.MIN_FONT_PT)
            if i == 1:
                ax.set_xlabel("reserve fraction $m/N$")
            if j == 0:
                ax.set_ylabel(stitle)
    loss = r[r.method.isin([m[0] for m in METHODS])].theta_chat_loss.abs().max() * 100
    fig.text(0.99, -0.13, f"search-set cost $|\\theta(\\hat c)$ loss$|\\leq${loss:.2f} pt", ha="right", va="center", fontsize=style.MIN_FONT_PT)
    h = [mpl.lines.Line2D([], [], color=style.OI["vermillion"], marker="o", mfc="none", ls="", ms=4, label="R0 naive (no reserve)")]
    h += [mpl.lines.Line2D([], [], color=c, marker=mk, ms=5 if mk == "*" else 3.4, lw=0.9, label=n) for _, n, c, mk, _, _ in METHODS]
    fig.legend(handles=h, frameon=False, loc="lower center", ncol=2, bbox_to_anchor=(0.4, -0.2), columnspacing=1.0, handletextpad=0.3,
               fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
