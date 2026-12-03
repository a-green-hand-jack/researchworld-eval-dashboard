"""Fig. 1a: the reporting pipeline (conceptual; carries no data). `draw(ax, note)` is called by fig1_gap.py, which puts the
measured operating-point gap in `note`; run alone it draws the schematic without a number.
"""
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style


def box(ax, x, y, w, h, text, fc="#f2f2f2", ec="#444444"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.03",
                                fc=fc, ec=ec, lw=0.7))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=style.MIN_FONT_PT)


def arrow(ax, x0, y0, x1, y1, color="#444444", ls="-"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=7,
                                 lw=0.8, color=color, ls=ls))


def draw(ax, note=""):
    """One horizontal strip (x 0-1, y 0-1) drawn for a 5.5 in x ~1.1 in axes."""
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    box(ax, 0.00, 0.36, 0.15, 0.40, "search set $S$\n($n$ items)", fc="#dcebf7")
    box(ax, 0.20, 0.36, 0.15, 0.40, "search over\n$K$ configs", fc="#f2f2f2")
    box(ax, 0.40, 0.36, 0.13, 0.40, "selected\n$\\hat c$", fc="#fbe3c8")
    box(ax, 0.60, 0.62, 0.20, 0.36, "reported $\\hat S$\n(acc. of $\\hat c$ on $S$)", fc="#f7d6cc")
    box(ax, 0.60, 0.14, 0.20, 0.36, "fresh items\n$\\theta(\\hat c)$", fc="#cfeadf")
    arrow(ax, 0.15, 0.56, 0.20, 0.56); arrow(ax, 0.35, 0.56, 0.40, 0.56)
    arrow(ax, 0.53, 0.62, 0.60, 0.80); arrow(ax, 0.53, 0.50, 0.60, 0.32)
    c = style.OI["vermillion"]
    arrow(ax, 0.80, 0.80, 0.86, 0.60, color=c); arrow(ax, 0.80, 0.32, 0.86, 0.50, color=c)
    ax.text(0.865, 0.55, "gap\n$G=\\hat S-\\theta(\\hat c)$", ha="left", va="center",
            fontsize=style.MIN_FONT_PT + 1, color=c)
    ax.text(0.00, 0.12, "reported on the same items that selected", ha="left", va="center",
            fontsize=style.MIN_FONT_PT, color="#555555")
    if note:
        ax.text(0.00, -0.08, note.strip(), ha="left", va="center", fontsize=style.MIN_FONT_PT, color=c)


if __name__ == "__main__":
    style.setup()
    fig, ax = plt.subplots(figsize=style.fig_size(1.0, 0.2))
    draw(ax)
    out = sys.argv[1] if len(sys.argv) > 1 else "figures/fig1a_schematic.pdf"
    import os; os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out); fig.savefig(out.replace(".pdf", ".png"), dpi=200)
