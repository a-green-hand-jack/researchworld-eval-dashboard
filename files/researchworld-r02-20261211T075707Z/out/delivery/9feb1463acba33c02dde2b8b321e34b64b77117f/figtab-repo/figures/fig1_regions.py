"""Fig. 1: split-conformal regions of three scores on the K=3 simplex, for a central and a boundary prediction.

Input : results/fig1_regions.csv  (experiment-repo, analysis/fig1_regions.py; see results/README.md)
Output: figures/fig1_regions.pdf  (native width 5.5 in, no rescaling)
Usage : python3 -I figures/fig1_regions.py [fig1_regions.csv] [out.pdf]
Everything drawn is a row of the input file; nothing is computed here except the planar projection of the
rows' own columns (x, y) and the splitting of a boundary into pieces where it jumps.
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figstyle as fs

SCORES = [("alpha_power_lam0", r"$\lambda=0$ (Aitchison)", "0"),
          ("alpha_power_lam0.5", r"$\lambda=\frac{1}{2}$", "0.5"),
          ("alpha_power_lam1", r"$\lambda=1$ (Euclidean)", "1")]
PANELS = [("centre", "prediction near the centre"), ("boundary", "prediction near the boundary")]
TRI = np.array([[0, 0], [1, 0], [0.5, np.sqrt(3) / 2], [0, 0]])


def pieces(xy, jump=0.03):
    """Split an ordered polyline where consecutive points are far apart (separate contour pieces)."""
    d = np.hypot(*np.diff(xy, axis=0).T)
    cuts = np.where(d > jump)[0] + 1
    return np.split(xy, cuts)


def main(csv, out):
    fs.apply()
    df = pd.read_csv(csv)
    fig, axes = plt.subplots(1, 2, figsize=(fs.TEXT_WIDTH_IN, 2.75))
    for ax, (ex, title) in zip(axes, PANELS):
        ax.plot(TRI[:, 0], TRI[:, 1], color="0.35", lw=0.8)
        d = df[df.example == ex]
        for fam, lab, key in SCORES:
            s = d[(d.score_family == fam) & (d.piece == "clipped_region_boundary")].sort_values("order")
            for k, seg in enumerate(pieces(s[["x", "y"]].to_numpy())):
                ax.plot(seg[:, 0], seg[:, 1], color=fs.LAMBDA_COLOURS[key], ls=fs.LINESTYLES[key],
                        label=lab if k == 0 else None)
        # the Euclidean ball before clipping: its coordinates c are the composition itself, so the part outside is drawn
        u = d[(d.score_family == "alpha_power_lam1") & (d.piece == "unclipped_ball_boundary")].sort_values("order")
        c = u[["c1", "c2", "c3"]].to_numpy()
        xy = np.stack([c[:, 1] + 0.5 * c[:, 2], np.sqrt(3) / 2 * c[:, 2]], 1)
        xy = np.vstack([xy, xy[:1]])
        ax.plot(xy[:, 0], xy[:, 1], color=fs.LAMBDA_COLOURS["1"], lw=0.6, ls=(0, (1, 2)), alpha=0.9,
                label="Euclidean ball before clipping")
        yh = d[["yhat1", "yhat2", "yhat3"]].iloc[0].to_numpy()
        ax.plot([yh[1] + 0.5 * yh[2]], [np.sqrt(3) / 2 * yh[2]], marker="+", color="k", ms=6, mew=1.0,
                ls="none", label=r"prediction $\hat y$")
        ax.set_title(title)
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_xlim(-0.12, 1.12); ax.set_ylim(-0.25, 0.95)
        for (px, py, t) in [(0, 0, "1"), (1, 0, "2"), (0.5, np.sqrt(3) / 2, "3")]:
            ax.annotate(t, (px, py), xytext=(0, -9 if t != "3" else 4), textcoords="offset points",
                        ha="center", fontsize=fs.MIN_FONT_PT, color="0.35")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.14, wspace=0.02)
    fig.savefig(out)
    print(out, fig.get_size_inches())


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    csv = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "results", "fig1_regions.csv")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "fig1_regions.pdf")
    main(csv, out)
