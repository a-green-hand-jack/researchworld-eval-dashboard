"""F1: pipeline schematic (appendix). Carries no result: boxes and arrows only.
Usage: python f1_pipeline.py out.pdf
"""
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import style


def box(ax, x, y, w, h, text, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02",
                                fc=fc, ec="black", lw=0.7))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=style.TICK, linespacing=1.25)


def arrow(ax, p, q, rad=0.0):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", lw=0.8, color="black",
                                                    connectionstyle=f"arc3,rad={rad}"))


def main(out_path):
    style.apply()
    fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH, 2.7), constrained_layout=False)
    fig.subplots_adjust(0.01, 0.01, 0.99, 0.99)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    src, tgt, out = "#DCEBF5", "#FBE3D3", "#E8E8E8"
    w, h = 0.29, 0.30
    box(ax, 0.01, 0.66, w, h, "Source history\n$S$ models $\\times$ $N$ items,\n0/1 answers", src)
    box(ax, 0.355, 0.66, w, h, "Select $k \\ll N$ items\n(from sources only;\ninclusion prob. $\\pi(i)$)", src)
    box(ax, 0.70, 0.66, w, h, "Run the target model\non the $k$ items:\nanswers $y(i)$", tgt)
    box(ax, 0.01, 0.27, w, h, "Impute the other $N-k$\nitems: $m(i)$ from an\nitem model of the sources", src)
    box(ax, 0.355, 0.27, w, h, "Predict the full score\n$\\hat S$: imputed values plus a\nweighted correction on the $k$", out)
    box(ax, 0.70, 0.27, w, h, "Compare with the true\nscore over all $N$ items\n(incl. the $k$ sampled)", out)
    arrow(ax, (0.30, 0.81), (0.355, 0.81)); arrow(ax, (0.645, 0.81), (0.70, 0.81))
    arrow(ax, (0.80, 0.66), (0.56, 0.57), rad=0.3); arrow(ax, (0.15, 0.66), (0.15, 0.57))
    arrow(ax, (0.30, 0.42), (0.355, 0.42)); arrow(ax, (0.645, 0.42), (0.70, 0.42))
    ax.text(0.5, 0.12, "error $=$ sampling noise (which $k$ items) $+$ imputation bias (how the rest is filled in)",
            ha="center", va="center", fontsize=style.TICK)
    ax.text(0.5, 0.03, "ESS $=$ the $k$ of a simple random sample (with finite-population correction) with the same MSE",
            ha="center", va="center", fontsize=style.TICK)
    fig.savefig(out_path)


if __name__ == "__main__":
    main(sys.argv[1])
