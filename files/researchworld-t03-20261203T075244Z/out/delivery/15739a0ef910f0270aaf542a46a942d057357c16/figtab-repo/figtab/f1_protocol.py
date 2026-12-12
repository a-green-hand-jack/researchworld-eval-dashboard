"""F1: protocol schematic (no data). Usage: python f1_protocol.py OUTDIR"""
import sys, pathlib
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import style as S

S.apply()
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
fig, ax = plt.subplots(figsize=(S.W, 2.2)); ax.axis("off"); ax.set_xlim(-1, 101.7); ax.set_ylim(0, 36)


def box(x, y, w, h, text, fc="#f4f3ef", ec=S.INK2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1.2", fc=fc, ec=ec, lw=0.8))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=7)


def arrow(a, b, color=S.INK2):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=color))


box(0, 12, 17, 12, "model $f$,\ninstance $x$,\nbackground $B$")
box(22, 12, 25, 12, "value function\n$v(S)=\\mathbb{E}_b\\,f(x_S,b_{S^c})$")
arrow((17.4, 18), (21.6, 18))
box(50, 25, 32, 9, "explainer, budget $m$,\nseed $s$: $\\hat\\phi_s$", fc="#e3edf9", ec=S.BLUE)
box(50, 0.5, 32, 10.5, "exact $\\phi$ (enumeration;\nclosed form at $d$=279)", fc="#e1f4ec", ec=S.AQUA)
arrow((47.4, 20), (49.6, 28)); arrow((47.4, 16), (49.6, 7))
box(84.5, 25, 16.5, 9, "noise:\nspread over $s$", fc="#fdeae2", ec=S.ORANGE)
box(84.5, 1, 16.5, 9, "error:\n$\\hat\\phi_s-\\phi$", fc="#fdeae2", ec=S.ORANGE)
arrow((82.4, 29.5), (84.1, 29.5)); arrow((82.4, 5.5), (84.1, 5.5)); arrow((66, 24.6), (66, 11.4))
ax.text(67.5, 17.5, "compare", fontsize=7, color=S.INK2, va="center")
S.check_min_font(fig)
fig.savefig(out / "f1_protocol.pdf")
