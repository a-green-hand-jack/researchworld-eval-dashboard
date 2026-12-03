"""F1: setting and 2x2 schematic (data-independent). Where source records enter: design and/or predictor."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "common"))
import style
from matplotlib.patches import FancyBboxPatch
import matplotlib.pyplot as plt
import numpy as np

style.apply()
W = style.fig_width(1.0)
fig = plt.figure(figsize=(W, 2.0))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

# left: the data
rng = np.random.default_rng(0)       # drawing only: a stylised 0/1 pattern, not data
M = (rng.random((6, 14)) < np.linspace(.85, .35, 6)[:, None]).astype(float)
ax_m = fig.add_axes([0.04, 0.30, 0.25, 0.50])
ax_m.imshow(M, cmap="Greys", vmin=0, vmax=1.6, aspect="auto", interpolation="nearest")
ax_m.set_xticks([]); ax_m.set_yticks([])
for s in ax_m.spines.values(): s.set_visible(True)
ax_m.set_title("source records\n($m$ models × $n$ items, 0/1)", fontsize=style.MIN_PT + 1)
ax.text(0.165, 0.18, "target model: run on\n$k \ll n$ items only", ha="center", va="top", fontsize=style.MIN_PT + 1)
ax.annotate("", xy=(0.165, 0.30), xytext=(0.165, 0.20), arrowprops=dict(arrowstyle="-", lw=0.5))

# right: 2x2
x0, y0, cw, ch = 0.45, 0.12, 0.265, 0.30
ax.text(x0 + 1.0 * cw, 0.93, "predictor (control variate)", ha="center", fontsize=style.MIN_PT + 1, fontweight="bold")
ax.text(x0 + 0.5 * cw, 0.86, "none", ha="center", fontsize=style.MIN_PT + 1)
ax.text(x0 + 1.5 * cw, 0.86, "from source records", ha="center", fontsize=style.MIN_PT + 1)
ax.text(x0 - 0.135, y0 + 1.0 * ch, "design: which $k$ items", ha="center", va="center", rotation=90, fontsize=style.MIN_PT + 1, fontweight="bold")
ax.text(x0 - 0.01, y0 + 1.55 * ch, "uniform", ha="right", va="center", fontsize=style.MIN_PT + 1)
ax.text(x0 - 0.01, y0 + 0.45 * ch, "source-\ninformed", ha="right", va="center", fontsize=style.MIN_PT + 1)
cells = [("informed", 0, 0, "stratified / Neyman\nHT mean"), ("informed+pred", 1, 0, "informed design\n+ difference estimator"),
         ("uniform", 0, 1, "simple random\nsample mean"), ("uniform+pred", 1, 1, "random sample\n+ difference estimator")]
for key, i, j, txt in cells:
    c = style.CELLS[key]
    ax.add_patch(FancyBboxPatch((x0 + i * cw + .008, y0 + j * ch + .01), cw - .016, ch - .02,
                                boxstyle="round,pad=0,rounding_size=0.01", fc="white", ec=c["color"], lw=1.6))
    ax.text(x0 + (i + .5) * cw, y0 + (j + .5) * ch, txt, ha="center", va="center", fontsize=style.MIN_PT + 1)
    ax.plot([x0 + i * cw + .02], [y0 + (j + 1) * ch - .045], marker=c["marker"], color=c["color"], ms=5)
ax.text(x0 + cw, 0.045, "all four cells: same k, same targets, same draws", ha="center", fontsize=style.MIN_PT + 1)
style.save(fig, pathlib.Path(__file__).parent / "f1_setting.pdf")
