"""Fig 1: design schematic (no data). Three senses of reliability and protocols F and R.

Usage: python3 fig1_design.py OUTPUT.pdf
Symbols only; nothing here is a measurement. Built at the placed width (0.62 of \\linewidth,
no scaling in LaTeX); the numbers 1-3 are explained in the caption.
"""
import sys
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import style

style.apply()
C = style.COLOR
W = 3.41                 # in: 0.62 of \\linewidth, as placed by the paper
H = 1.90
fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W); ax.set_ylim(0.2, 0.2 + H); ax.axis("off")
FS = style.MIN_PT
FM = style.MATH_PT       # text with indices: sub/superscripts render at 70%


def box(x, y, w, h, text, ec="black", fc="white", lw=0.8, fs=FS, color="black"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.04",
                                ec=ec, fc=fc, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color)


def arrow(p, q, color="black", style_="-|>", lw=0.8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style_, mutation_scale=7, lw=lw, color=color,
                                 shrinkA=0, shrinkB=0))


LW = 1.62                # width of the left column
box(0.03, 1.80, LW, 0.26, "model $f$, instance $x$")
for (by, ry, bg, tag, f0) in ((1.42, 1.06, "F: fixed background $b$", "F", 0),
                              (0.62, 0.26, "R: own background $b_r$", "R", 0)):
    box(0.03, by, LW, 0.26, bg, ec=C["grey"])
    arrow((0.03 + LW / 2, by), (0.03 + LW / 2, ry + 0.28), lw=0.7)
    for i, lab in enumerate(["$\\hat\\phi_1$", "$\\hat\\phi_2$", "$\\cdots$", "$\\hat\\phi_R$"]):
        x = 0.03 + 0.42 * i
        if lab == "$\\cdots$":
            ax.text(x + 0.17, ry + 0.14, lab, ha="center", va="center", fontsize=FM)
        else:
            box(x, ry, 0.34, 0.28, lab, ec=C["run"], lw=1.0, color=C["run"], fs=FM)

RX, RW = 2.02, 1.36      # right column: references
box(RX, 1.45, RW, 0.44, "$\\phi^\\ast_F$: exact\nfor $b$", ec=C["ref"], lw=1.1, fs=FM)
box(RX, 0.74, RW, 0.58, "$\\phi^\\ast_R$: large\nreference\nbackground", ec=C["ref"], lw=1.1, fs=FM)
box(RX, 0.22, RW, 0.44, "retrained $f_s$:\n$\\phi^\\ast(f_s)$", ec=C["seed"], lw=1.1, fs=FM)

# numbered comparisons; the caption names them
arrow((0.20, 1.01), (0.45, 1.01), style_="<|-|>", color=C["run"], lw=0.9)             # 1 run vs run
ax.text(0.58, 1.01, "1", ha="left", va="center", fontsize=FS, color=C["run"], weight="bold")
arrow((LW + 0.05, 1.20), (RX, 1.62), style_="<|-|>", color=C["ref"], lw=0.9)         # 2 run vs reference
ax.text(1.80, 1.52, "2", ha="center", va="center", fontsize=FS, color=C["ref"], weight="bold")
arrow((LW + 0.05, 0.42), (RX, 0.95), style_="<|-|>", color=C["ref"], lw=0.9)
ax.text(1.80, 0.88, "2", ha="center", va="center", fontsize=FS, color=C["ref"], weight="bold")
arrow((LW + 0.05, 0.34), (RX, 0.40), style_="<|-|>", color=C["seed"], lw=0.9)         # 3 noise vs seed
ax.text(1.84, 0.50, "3", ha="center", va="center", fontsize=FS, color=C["seed"], weight="bold")
fig.savefig(sys.argv[1])
