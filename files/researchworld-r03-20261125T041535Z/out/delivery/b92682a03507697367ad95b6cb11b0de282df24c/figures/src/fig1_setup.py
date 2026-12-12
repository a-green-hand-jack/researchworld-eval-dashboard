"""F1: setup schematic (no data). Run: python3 fig1_setup.py <outdir>

Shows the history matrix, the new row split into run set S (inside the
candidate pool C) and fixed targets T, and that T is fixed independently of S.
"""
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import style

style.apply()
out = sys.argv[1] if len(sys.argv) > 1 else "."
fig, ax = plt.subplots(figsize=(style.FULL, 1.9))
ax.set_axis_off(); ax.set_xlim(0, 11); ax.set_ylim(-1.2, 5.2)
rng = np.random.default_rng(0)           # only hides which history cells are drawn missing
nC, nT, M = 8, 3, 6
x0, gap = 0.0, 0.5
for i in range(M):
    for j in range(nC + nT):
        x = x0 + j * 0.62 + (gap if j >= nC else 0)
        miss = rng.random() < 0.15
        fc = "#ffffff" if miss else ("#c8d9ef" if j < nC else "#f5d3c3")
        ax.add_patch(Rectangle((x, 4 - i * 0.62), 0.58, 0.58, fc=fc, ec=style.INK2, lw=0.4,
                               hatch="////" if miss else None))
# new row
yr = -0.45
for j in range(nC + nT):
    x = x0 + j * 0.62 + (gap if j >= nC else 0)
    inS = j in (1, 4, 6)
    if j < nC:
        fc = style.COLORS["blue"] if inS else "#ffffff"
    else:
        fc = "#ffffff"
    ax.add_patch(Rectangle((x, yr), 0.58, 0.58, fc=fc, ec=style.INK,
                           lw=0.9 if (inS or j >= nC) else 0.4,
                           ls="-" if (inS or j < nC) else "-"))
    if j >= nC:
        ax.text(x + 0.29, yr + 0.29, "?", ha="center", va="center", color=style.COLORS["orange"], fontsize=style.MIN_PT + 2)
xC = x0 + nC * 0.62 / 2 - 0.15
xT = x0 + nC * 0.62 + gap + nT * 0.62 / 2 - 0.15
ax.text(xC, 4.75, "candidate pool $C$", ha="center", fontsize=style.MIN_PT + 1)
ax.text(xT, 4.75, "targets $T$", ha="center", fontsize=style.MIN_PT + 1)
ax.text(-0.15, 2.4, "history models", rotation=90, va="center", ha="right", fontsize=style.MIN_PT + 1)
ax.text(-0.15, yr + 0.29, "new model", va="center", ha="right", fontsize=style.MIN_PT + 1)
ax.text(xC, -0.95, "run $k$ of $C$ (filled): set $S$", ha="center", fontsize=style.MIN_PT + 1)
ax.text(xT, -0.95, "inferred (never run)", ha="center", fontsize=style.MIN_PT + 1)
ax.text(x0 + 11 * 0.62 + gap + 0.3, 4.4, "hatched: missing in history", fontsize=style.MIN_PT, color=style.INK2, va="top")
txt = ("1. $T$ fixed, independent of $S$\n2. $S$ chosen from history only\n"
       "3. new row held out of fitting\n4. error on the same $T$ for every $k$")
ax.text(x0 + 11 * 0.62 + gap + 0.3, 3.2, txt, fontsize=style.MIN_PT, va="top", linespacing=1.5)
fig.savefig(f"{out}/F1_setup.pdf")
fig.savefig(f"{out}/F1_setup.png")
