"""Shared figure style: NeurIPS one-column text block (5.5 in), printed size, no rescaling.

Type: >= 7 pt for every printed label at the final width (venue floor, VENUE.md).
Colours: Okabe-Ito (colour-blind safe); every series also differs in marker/line style so
figures read in black-and-white print.
"""
import matplotlib as mpl

FULL = 5.5   # inches, \linewidth
HALF = 2.7   # inches, side-by-side pair

OKABE = {
    "blue": "#0072B2", "orange": "#E69F00", "green": "#009E73", "red": "#D55E00",
    "purple": "#CC79A7", "sky": "#56B4E9", "yellow": "#F0E442", "black": "#000000",
    "grey": "#555555",
}


def apply():
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,          # embedded TrueType, no Type 3
        "font.family": "serif",
        "font.serif": ["DejaVu Serif"],
        "mathtext.fontset": "dejavuserif",
        "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
        "axes.linewidth": 0.7, "lines.linewidth": 1.3, "lines.markersize": 4,
        "xtick.major.width": 0.7, "ytick.major.width": 0.7,
        "xtick.major.size": 3, "ytick.major.size": 3,
        "legend.frameon": False, "legend.handlelength": 1.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })


def save(fig, path, width=FULL, tol=0.01):
    """Save with the tight bounding box exactly `width` inches wide, so the PDF prints 1:1 at \\linewidth.

    The canvas is widened (or narrowed) until the tight box is `width` wide; height follows the layout.
    """
    for _ in range(8):
        fig.canvas.draw()
        bb = fig.get_tightbbox(fig.canvas.get_renderer())
        if abs(bb.width - width) < tol:
            break
        w, h = fig.get_size_inches()
        fig.set_size_inches(w + (width - bb.width), h)
    fig.savefig(path)
