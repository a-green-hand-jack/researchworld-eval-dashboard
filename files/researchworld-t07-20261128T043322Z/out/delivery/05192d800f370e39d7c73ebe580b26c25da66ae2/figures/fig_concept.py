"""Fig. 1 (concept schematic, no data): sources' item matrix -> selection -> target on n items -> estimator."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "common"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
import style

style.apply()
fig = plt.figure(figsize=(style.TEXT_WIDTH_IN, 1.75))
ax = fig.add_axes([0, 0, 1, 1])  # fill the page: exactly \linewidth wide, so type is at natural size
ax.set_xlim(-1, 100); ax.set_ylim(0, 40); ax.axis("off")
B, O, G, V = (style.OKABE[k] for k in ("blue", "orange", "green", "verm"))

def box(x, y, w, h, text, fc="#f2f2f2", ec="#444444", ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc=fc, ec=ec, lw=0.8, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=style.MIN_PT, linespacing=1.4)

def arrow(x0, y0, x1, y1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, lw=0.9, color="#333333"))

# (1) source matrix (grid, items = columns, sources = rows)
for r in range(5):
    for c in range(8):
        ax.add_patch(Rectangle((1 + c * 2.4, 14 + r * 2.8), 2.2, 2.6,
                               fc=B if (r * 5 + c * 3) % 7 < 4 else "white", ec="#444", lw=0.4))
ax.text(10.5, 29.5, "(1) Sources:\n$M$ models, $N$ items", ha="center", va="bottom",
        fontsize=style.MIN_PT, linespacing=1.4)
ax.text(10.5, 11.5, "all items known", ha="center", va="top", fontsize=style.MIN_PT, color="#444444")
arrow(21, 21, 24.5, 21)
# (2) selection
box(25, 11, 22, 20, "(2) Choose\n$n\\ll N$ items\nfixed size,\nprob. $\\pi_j$")
arrow(47.5, 21, 51, 21)
# (3) target on n items
for c in range(8):
    ax.add_patch(Rectangle((52 + c * 1.9, 18.2), 1.7, 2.6, fc=("white" if c in (1, 2, 4, 5, 6, 7) else O),
                           ec="#444", lw=0.4, alpha=1.0 if c in (0, 3) or True else 1))
ax.text(59.5, 25, "(3) New model:\nonly $n$ items run", ha="center", va="bottom",
        fontsize=style.MIN_PT, linespacing=1.4)
ax.text(59.5, 16, "rest not run", ha="center", va="top", fontsize=style.MIN_PT, color="#444444")
arrow(68, 21, 71, 21)
# (4) estimator
box(71.5, 9, 27.5, 24,
    "(4) Estimate:\nsource-based $\\hat f_j$ +\nweighted residuals\non the $n$ items",
    fc="#fff7e6", ec=V)
ax.text(85.5, 7, "unbiased if $\\hat f$ uses\nno target labels", ha="center", va="top", fontsize=style.MIN_PT, color=V, linespacing=1.4)
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_concept.pdf"), bbox_inches=None, pad_inches=0)
print("ok")
