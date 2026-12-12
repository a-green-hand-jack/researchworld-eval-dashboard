"""Appendix Fig. A2: log-only gap prediction against the measured gap on SYNTHETIC matrices with known truth.

Reads: results/synth_gap.csv (one row per synthetic pool x search x n; G_meas = mean gap over replicates, G_pred / G_pred_pr =
log-only prediction with the null-bootstrap / participation-ratio K_eff; G_pred_sd = SD of the prediction over replicates).
The panel statistics are computed here from that file: bias = mean(predicted - measured) over the cells of the search;
"cover" = share of cells whose measured gap lies within predicted +/- 1.645 G_pred_sd (this reproduces experiment-repo's
results/synth_gap_summary.csv to four decimals).
Writes: figures/figA2_synth_prediction.pdf. Every point is a simulated pool (generic latent-difficulty model, not fitted to the
real matrix); the panels say so.
Usage: figA2_synth_prediction.py [SYNTH_GAP.csv] [OUT.pdf]
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

SEARCH = {"random": "random search", "sh": "successive halving"}
VARIANT = [("G_pred", "effective $K$, null bootstrap", "o", True), ("G_pred_pr", "effective $K$, participation ratio", "D", False)]


def stats(x, pcol):
    e = x[pcol] - x.G_meas
    return e.mean(), float(((x.G_meas - x[pcol]).abs() <= 1.645 * x.G_pred_sd).mean())


def main(src, out):
    style.setup()
    d = pd.read_csv(src)
    Ks = sorted(d.K.unique())
    cmap = plt.get_cmap("Blues")
    col = {k: cmap(0.3 + 0.7 * i / (len(Ks) - 1)) for i, k in enumerate(Ks)}
    fig, axes = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.52), sharex=True, sharey=True)
    for ax, (key, title) in zip(axes, SEARCH.items()):
        x = d[d.search == key]
        for pcol, _, mk, filled in VARIANT:
            for k in Ks:
                z = x[x.K == k]
                ax.scatter(z.G_meas * 100, z[pcol] * 100, s=7, marker=mk, linewidths=0.5,
                           facecolors=col[k] if filled else "none", edgecolors=col[k] if filled else col[k], alpha=0.8)
        hi = 20
        ax.plot([0, hi], [0, hi], color="#555555", lw=0.6, ls="--", zorder=0)
        ax.set_xlim(0, hi); ax.set_ylim(0, 26)
        ax.set_title(f"{title} (synthetic)", loc="left", fontsize=style.MIN_FONT_PT + 1)
        ax.set_xlabel("measured gap (pt)")
        h2 = []
        for pcol, lab, mk, filled in VARIANT:
            b, c = stats(x, pcol)
            stat = f"bias {b*100:+.1f} pt, 90% cover {c*100:.0f}%".replace("-", "\u2212")
            h2.append(mpl.lines.Line2D([], [], ls="", marker=mk, ms=4, mfc=("#444" if filled else "none"), mec="#444",
                                       label=f"{lab}\n{stat}"))
        ax.legend(handles=h2, frameon=False, loc="upper left", handletextpad=0.2, borderaxespad=0.1, labelspacing=0.5)
    axes[0].set_ylabel("predicted gap (pt)")
    # K legend (colour) and variant legend (marker) in one box
    h = [mpl.lines.Line2D([], [], ls="", marker="o", ms=4, color=col[k], label=f"{k}") for k in Ks]
    axes[1].add_artist(axes[1].get_legend())
    axes[1].legend(handles=h, title="$K$", frameon=False, loc="lower right", ncol=3, handletextpad=0.1,
                         columnspacing=0.8, borderaxespad=0.1, title_fontsize=style.MIN_FONT_PT)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out); fig.savefig(out.replace(".pdf", ".png"), dpi=200)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if len(a) > 0 else "results/synth_gap.csv", a[1] if len(a) > 1 else "figures/figA2_synth_prediction.pdf")
