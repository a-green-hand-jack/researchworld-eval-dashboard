"""Shared figure style: one colour/marker per score family in every figure.

Sizes from VENUE.md (NeurIPS 2026): text width 5.5 in, two panels <= 2.7 in each;
tick/legend text >= 7 pt and axis labels 8 pt at the printed size, so every figure is
drawn at its final width and included with width=\\linewidth, never rescaled.
"""
import matplotlib as mpl

# Okabe-Ito (colour-blind safe); fixed order, never cycled
FAMILY = {
    "metric": "#0072B2",
    "log-ratio": "#D55E00",
    "density": "#009E73",
    "modifier": "#CC79A7",
    "external": "#E69F00",
    "oracle": "#000000",
}
MARKER = {"metric": "o", "log-ratio": "s", "density": "^", "modifier": "D", "external": "v", "oracle": "x"}

WIDTH_FULL_IN = 5.5    # text width, inches
WIDTH_HALF_IN = 2.7    # half-width panel, inches
MIN_PT = 7.0           # tick/legend/annotation text at printed size


def apply(exact_width=False):
    """exact_width: keep the canvas at the drawn size (no tight crop), so a figure drawn at
    WIDTH_FULL_IN is included at width=\\linewidth with scale exactly 1."""
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["STIXGeneral"],
        "mathtext.fontset": "stix",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8,
        "xtick.labelsize": MIN_PT,
        "ytick.labelsize": MIN_PT,
        "legend.fontsize": MIN_PT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "lines.linewidth": 1.2,
        "lines.markersize": 4.5,
        "grid.linewidth": 0.4,
        "grid.color": "#dddddd",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "standard" if exact_width else "tight",
        "savefig.pad_inches": 0.02,
    })
