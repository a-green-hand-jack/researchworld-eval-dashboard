"""Fig. 1: setting and estimator schematic. Contains no results; says what the design guarantees vs what the predictor bets on."""
import sys, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import style

def box(ax, x, y, w, h, text, fc, ec="#333333", fs=8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015", fc=fc, ec=ec, lw=0.9))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs)

def arrow(ax, p, q):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8, lw=0.9, color="#333333"))

def main(out):
    style.apply()
    fig, ax = plt.subplots(figsize=(style.COL, 3.0))
    ax.set_xlim(-0.01, 1.01); ax.set_ylim(0, 1); ax.axis("off"); ax.grid(False)
    box(ax, 0.00, 0.58, 0.18, 0.38, "Source models\n$\\times$ all $N$ items\n(0/1 matrix)", "#E8F1F8")
    box(ax, 0.00, 0.04, 0.18, 0.38, "New model:\nrun on $n\\ll N$\nitems only", "#FDF1DC")
    box(ax, 0.22, 0.70, 0.38, 0.27, "Single phase: $n$ random items;\nfit $g$ (source models\n+ these items)", "#FDF1DC")
    box(ax, 0.22, 0.36, 0.38, 0.27, "Two phase (1): pilot S1, $n/2$\nitems, run exactly; fit $g$\non source models + S1", "#FDF1DC")
    box(ax, 0.22, 0.03, 0.38, 0.27, "Two phase (2): draw S2 from\nthe rest, $\\pi \\propto \\sqrt{v}$,\n$v$ from source models", "#FDF1DC")
    box(ax, 0.66, 0.66, 0.34, 0.31, "Plug-in or cross-fit AIPW:\nno design guarantee;\nerror rests on $g$", "#F8E6DD")
    box(ax, 0.66, 0.03, 0.34, 0.60, "$\\hat\\theta$ = pilot exact + $g$ on the rest\n+ $(y-g)/\\pi$ on S2\n\nDesign: $\\hat\\theta$ unbiased\ngiven S1\nBet on $g$: variance,\ninterval coverage", "#E5F3EC")
    arrow(ax, (0.18, 0.80), (0.22, 0.83)); arrow(ax, (0.18, 0.20), (0.22, 0.47)); arrow(ax, (0.18, 0.70), (0.22, 0.50))
    arrow(ax, (0.41, 0.36), (0.41, 0.30)); arrow(ax, (0.60, 0.835), (0.66, 0.815)); arrow(ax, (0.60, 0.165), (0.66, 0.165))
    fig.savefig(out)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "paper/figures/fig1_setting.pdf")
