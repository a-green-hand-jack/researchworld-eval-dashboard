"""Shared look of every figure: ICML 2027 geometry (one column 3.25 in, text width 6.75 in), Times-compatible
Type-1 fonts through matplotlib's pgf backend (pdflatex), smallest printed text 7 pt, Okabe-Ito colours with a
marker and line style per rule so the figure also reads in greyscale."""
import matplotlib
matplotlib.use("pgf")
import matplotlib.pyplot as plt

COL, FULL = 3.25, 6.75          # inches
FS = 7.0                        # smallest printed type size (pt); figures are placed at 100% width
plt.rcParams.update({
    "pgf.texsystem": "pdflatex", "pgf.rcfonts": False, "font.family": "serif",
    "pgf.preamble": r"\usepackage[T1]{fontenc}\usepackage{newtxtext,newtxmath}",
    "font.size": FS, "axes.labelsize": FS, "axes.titlesize": FS, "xtick.labelsize": FS, "ytick.labelsize": FS,
    "legend.fontsize": FS, "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 3.2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "xtick.minor.size": 1.5, "ytick.minor.size": 1.5, "xtick.minor.width": 0.5, "ytick.minor.width": 0.5,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "legend.handlelength": 1.8,
    "legend.borderaxespad": 0.2, "legend.labelspacing": 0.25, "legend.columnspacing": 1.0,
    "axes.grid": True, "grid.color": "0.88", "grid.linewidth": 0.4, "axes.axisbelow": True,
    "figure.dpi": 150, "savefig.dpi": 300, "pdf.compression": 6,
})

# rule -> (label, colour, linestyle, marker)
RULES = {
    "mean":      ("mean",        "#0072B2", "-",  "o"),
    "micro":     ("item-weighted mean", "#56B4E9", (0, (4, 1.5)), "s"),
    "median":    ("median",      "#D55E00", "-",  "^"),
    "min":       ("min",         "#CC79A7", (0, (4, 1.5)), "v"),
    "plurality": ("plurality",   "#009E73", "-",  "D"),
    "borda":     ("Borda",       "#E69F00", (0, (1, 1)), "P"),
    "copeland":  ("Copeland",    "#444444", (0, (3, 1, 1, 1)), "X"),
}
def rl(rule): return RULES[rule][0]
def sty(rule, marker=True, **kw):
    _, c, ls, mk = RULES[rule]
    d = dict(color=c, ls=ls)
    if marker: d.update(marker=mk, mfc=c, mec=c)
    d.update(kw); return d

def panel_label(ax, s, dx=-0.0, dy=1.04):
    ax.text(dx, dy, s, transform=ax.transAxes, fontweight="bold", fontsize=FS + 0.5, va="bottom", ha="left")

def save(fig, path):
    fig.savefig(path, bbox_inches=None); plt.close(fig)
