"""Fig 1: the problem and the two decisions. Schematic only: no data, no numbers.

Usage: python figures/fig1_setup.py <outdir>
Cell pattern is illustrative (drawn by a fixed rule, not a measurement).
"""
import sys, os
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from style import COL, INK, LIGHT

style.apply()
M, N, k_cols = 7, 12, (1, 4, 8)          # drawing sizes only
tgt_cols = (3, 6, 10)
rng = np.random.default_rng(0)           # only for where the holes are drawn
holes = rng.random((M, N)) < 0.22

fig, ax = plt.subplots(figsize=(style.WIDTH_IN, 3.3))
ax.set_xlim(-2.6, N + 2.4); ax.set_ylim(-5.7, M + 1.3); ax.axis("off")

for i in range(M):
    for j in range(N):
        fc = "white" if holes[i, j] else "#BFD7EA"
        ax.add_patch(Rectangle((j, M - 1 - i), 1, 1, fc=fc, ec="white", lw=1.0))
        if holes[i, j]:
            ax.add_patch(Rectangle((j + .3, M - 1 - i + .3), .4, .4, fc="none",
                                   ec=LIGHT, lw=0.5, ls=":"))
ax.text(-0.15, M / 2, "M historical models", rotation=90, ha="right", va="center")
ax.text(N / 2, M + 0.95, "N benchmarks", ha="center", va="bottom")
ax.text(N + 0.1, M - 0.5, "white = not run\nin the history", ha="left", va="top",
        fontsize=style.MIN_PT, color="#555555")

# new row
y0 = -2.1
for j in range(N):
    if j in k_cols:
        fc, ec = COL["orange"], INK
    elif j in tgt_cols:
        fc, ec = "white", COL["vermillion"]
    else:
        fc, ec = "#EEEEEE", "white"
    ax.add_patch(Rectangle((j, y0), 1, 1, fc=fc, ec=ec, lw=1.2 if j in tgt_cols else 1.0))
    if j in tgt_cols:
        ax.text(j + .5, y0 + .5, "?", ha="center", va="center", color=COL["vermillion"])
ax.text(-0.15, y0 + .5, "new model", ha="right", va="center")

# arrows from S cells to the matrix, and a key
for j in k_cols:
    ax.annotate("", xy=(j + .5, y0 + 1.05), xytext=(j + .5, y0 + 1.9),
                arrowprops=dict(arrowstyle="->", color=COL["orange"], lw=1))
keys = [(COL["orange"], INK, "S: run on the new model (k benchmarks from pool C): decision 1, selection"),
        ("white", COL["vermillion"], "T: held-out targets, inferred and scored: decision 2, inference"),
        ("#EEEEEE", "white", "rest of pool C: not used")]
for n, (fc, ec, txt) in enumerate(keys):
    ky = -3.55 - 0.85 * n
    ax.add_patch(Rectangle((-2.4, ky), .5, .5, fc=fc, ec=ec, lw=1.2))
    ax.text(-1.6, ky + .25, txt, ha="left", va="center", fontsize=style.MIN_PT)
out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)
fig.subplots_adjust(0, 0, 1, 1)
fig.savefig(os.path.join(out, "fig1_setup.pdf"))
