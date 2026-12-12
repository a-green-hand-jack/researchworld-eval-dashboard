"""Shared figure style: widths, type sizes, colours, and the checks every figure passes before it is saved.

Venue (NeurIPS 2026, one column; `venue-repo` VENUE.md / BUDGET.md): text width 5.5 in, two panels 2.65 in
with 0.2 in between, figure height <= 2.6 in, prints at 100 % (nothing is rescaled in LaTeX).
The venue states no minimum type size for figures; we use 7 pt as the floor for any text and 8 pt for axis labels.
"""
import matplotlib as mpl

TEXT_W = 5.5          # inches, full text width
PANEL_W = 2.65        # inches, one of two panels side by side
MAX_H = 2.6           # inches
MIN_PT = 7.0          # smallest type anywhere in a figure
LABEL_PT = 8.0        # axis labels

# Okabe-Ito colour-blind-safe set; marks and line styles repeat the identity so figures survive greyscale.
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X"]
LINES = ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), "-"]


def apply():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "font.size": MIN_PT, "axes.labelsize": LABEL_PT, "axes.titlesize": LABEL_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "figure.titlesize": LABEL_PT, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 3.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "grid.linewidth": 0.4, "grid.alpha": 0.35, "axes.grid": True, "axes.axisbelow": True,
        "legend.frameon": False, "legend.handlelength": 1.8, "legend.borderaxespad": 0.2,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "standard", "mathtext.fontset": "stix",
    })


def check(fig):
    """Raise if the figure is wider/taller than the venue allows or has text below the floor."""
    w, h = fig.get_size_inches()
    if w > TEXT_W + 1e-6 or h > MAX_H + 1e-6:
        raise ValueError(f"figure {w:.2f} x {h:.2f} in exceeds {TEXT_W} x {MAX_H}")
    bad = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
           if t.get_text().strip() and t.get_fontsize() < MIN_PT - 1e-6]
    if bad:
        raise ValueError(f"text below {MIN_PT} pt: {bad[:5]}")
