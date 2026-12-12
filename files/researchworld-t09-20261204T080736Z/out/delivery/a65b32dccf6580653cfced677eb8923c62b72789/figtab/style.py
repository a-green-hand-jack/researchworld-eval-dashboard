"""Shared figure style. Sizes are in inches / points at the width the paper places the figure.

Text width and minimum type size come from the venue (see VENUE below); every figure is drawn
at its placed width so that no scaling happens in LaTeX and axis/legend text is >= MIN_PT.
"""
import os

import matplotlib as mpl

# NeurIPS 2026 (venue-repo, venue/REQUIREMENTS.md): text block 5.5 in wide; \scriptsize >= 7 pt, \footnotesize >= 8 pt.
VENUE = {"text_width_in": 5.5, "column_width_in": 5.5, "min_pt": 7.0}
BASE_PT = 8.0  # axis labels, tick labels, legends; never below VENUE["min_pt"]

# Okabe-Ito (colour-blind safe); roles fixed across all figures
COLORS = {
    "theory": "#000000",
    "regression": "#0072B2",
    "dim": "#D55E00",        # difference in means
    "ht": "#009E73",         # HT / Hajek
    "oracle_exposure": "#CC79A7",
    "oracle_form": "#E69F00",
    "other": "#56B4E9",
    "grey": "#7F7F7F",
}


def apply():
    mpl.rcParams.update({
        "font.family": "serif",
        "mathtext.fontset": "cm",
        "font.size": BASE_PT,
        "axes.labelsize": BASE_PT,
        "axes.titlesize": BASE_PT,
        "xtick.labelsize": BASE_PT,
        "ytick.labelsize": BASE_PT,
        "legend.fontsize": BASE_PT,
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "lines.linewidth": 1.2,
        "lines.markersize": 3.5,
        "errorbar.capsize": 1.5,
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,  # embed TrueType, text stays text
        "ps.fonttype": 42,
    })


def width(frac=1.0):
    return VENUE["text_width_in"] * frac


def check_min_text(fig):
    """Raise if any text in the figure is below the venue's smallest size."""
    small = []
    for t in fig.findobj(mpl.text.Text):
        if t.get_text().strip() and t.get_visible() and t.get_fontsize() < VENUE["min_pt"] - 1e-6:
            small.append((t.get_text(), t.get_fontsize()))
    if small:
        raise ValueError(f"text below {VENUE['min_pt']} pt: {small[:5]}")


def save(fig, path):
    """Save `fig` and check the PDF at the width the paper places it at (the text width).

    The tight bounding box can make the page wider than the text block (a legend or label outside the axes); LaTeX then
    scales the figure down to \\linewidth and its type shrinks with it. Raise if the page is wider than the text block
    or if the type, scaled to the text width, falls below the venue's smallest size. Returns (width_in, height_in).
    """
    import pymupdf

    fig.savefig(path)
    page = pymupdf.open(path)[0].rect
    w_in, h_in = page.width / 72, page.height / 72
    scale = min(1.0, VENUE["text_width_in"] / w_in)
    smallest = min(t.get_fontsize() for t in fig.findobj(mpl.text.Text) if t.get_text().strip() and t.get_visible())
    if w_in > VENUE["text_width_in"] + 0.01 or smallest * scale < VENUE["min_pt"] - 1e-6:
        raise ValueError(f"{os.path.basename(path)}: page {w_in:.2f} x {h_in:.2f} in is wider than the text block "
                         f"({VENUE['text_width_in']} in); type placed at {smallest * scale:.2f} pt (venue minimum {VENUE['min_pt']} pt)")
    return w_in, h_in
