"""Shared figure style: one place for fonts, widths, colours and markers.

Widths and the smallest type size come from the venue (venue-repo); set them
once in VENUE below. Figures are drawn at the width the template places them
at, so no later scaling changes the type size.
"""
import matplotlib as mpl
import matplotlib.pyplot as plt

# NeurIPS 2026 (venue-repo/venue/README.md): one column, \linewidth = 397.485 pt = 5.5 in.
# The style floors are \footnotesize 8 pt and \scriptsize 7 pt; the venue sets no figure-text minimum,
# so figure text is drawn at 8 pt (nothing below 7 pt) at the width the figure is placed, never rescaled.
VENUE = dict(
    textwidth_in=397.485 / 72,    # full-width figure, \linewidth
    columnwidth_in=5.5,  # NeurIPS is single-column
    min_pt=8.0,          # tick/label/legend size; no text anywhere below 7 pt
)
SAVE_DIR = "figures/out"

# Okabe-Ito (colour-blind safe). One colour + marker per method, used in every figure.
METHODS = {
    "random":       ("#7f7f7f", "o", "--"),
    "greedy":       ("#0072B2", "s", "-"),
    "greedy_cost":  ("#009E73", "^", "-"),
    "heuristic":    ("#E69F00", "D", "-."),
    "lower_bound":  ("#000000", None, ":"),
    "floor":        ("#CC79A7", None, "--"),
    "predicted":    ("#D55E00", None, "-"),
}


def apply(width="full", aspect=0.62):
    """Set rcParams for a figure of the venue's width; returns (fig_w, fig_h) in inches."""
    w = VENUE["textwidth_in"] if width == "full" else VENUE["columnwidth_in"]
    s = VENUE["min_pt"]
    mpl.rcParams.update({
        "font.size": s, "axes.labelsize": s, "axes.titlesize": s,
        "xtick.labelsize": s, "ytick.labelsize": s, "legend.fontsize": s,
        "font.family": "serif", "mathtext.fontset": "cm",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "lines.markersize": 3.5,
        "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.0,
        "pdf.fonttype": 42,
    })
    return w, w * aspect


def panel_width(n):
    """Width in inches of one of n side-by-side panels placed in a full-width figure."""
    return VENUE["textwidth_in"] / n


def style(name):
    c, m, ls = METHODS[name]
    return dict(color=c, marker=m, linestyle=ls)


def save(fig, path, target_pt=397.485, tol_pt=0.5):
    """Save so the cropped PDF is as wide as the placed width (NeurIPS \\linewidth = 397.485 pt): the text then prints at
    the sizes set in apply(). The figure width is adjusted until the saved page has that width; type size is unchanged."""
    from pypdf import PdfReader
    for _ in range(8):
        fig.savefig(path)
        got = float(PdfReader(path).pages[0].mediabox.width)
        if abs(got - target_pt) < tol_pt:
            return
        fig.set_size_inches(fig.get_figwidth() * target_pt / got, fig.get_figheight())
    raise RuntimeError(f"{path}: width {got} pt did not converge to {target_pt}")
