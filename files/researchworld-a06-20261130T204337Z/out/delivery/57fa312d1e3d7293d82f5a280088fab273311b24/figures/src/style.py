"""Shared figure style: venue sizes in one place, colour-blind-safe palette, helpers.

Widths and the smallest type size come from venue-repo; values below are venue-repo#4's
(NeurIPS 2026; see docs/figure_specs.md).
Every figure script imports `setup()` and `fig_size()` so that a venue change is
one edit here and a rerun of `figures/make_figures.sh`.
"""
import matplotlib as mpl

# --- venue parameters (venue-repo#4, NeurIPS 2026) -------------------------
TEXT_WIDTH_IN = 5.5      # NeurIPS 2026 single column
MIN_FONT_PT = 7.0        # venue-repo#4: >=7 pt at placed width
# -------------------------------------------------------------------------------

# Okabe-Ito: distinguishable under the common colour-vision deficiencies and in greyscale-with-marker use.
OI = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7",
}
GREY = "#7a7a7a"

# Fixed colour per reporting method (colour follows the entity, never its rank).
METHOD_COLOR = {
    "R0 naive": OI["vermillion"], "R1 split": OI["blue"], "R2 cross-fit": OI["sky"],
    "R3 sel. bootstrap": OI["orange"], "R4 log correction": OI["green"],
    "R5 emp. Bayes": OI["purple"], "R6 conditional": "#444444", "R7 Ladder": GREY,
    "hybrid": OI["black"],
}
METHOD_MARKER = {k: m for k, m in zip(METHOD_COLOR, "osD^vP*Xo")}


def setup():
    mpl.rcParams.update({
        "font.family": "sans-serif", "font.size": MIN_FONT_PT + 1,
        "axes.labelsize": MIN_FONT_PT + 1, "axes.titlesize": MIN_FONT_PT + 1,
        "xtick.labelsize": MIN_FONT_PT, "ytick.labelsize": MIN_FONT_PT,
        "legend.fontsize": MIN_FONT_PT, "figure.dpi": 150,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "lines.markersize": 4,
        "grid.linewidth": 0.4, "grid.color": "#dddddd", "axes.grid": True,
        "axes.axisbelow": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })


def fig_size(frac=1.0, aspect=0.4):
    """Size in inches for a figure placed at `frac` of the text width (no later rescaling)."""
    w = TEXT_WIDTH_IN * frac
    return (w, w * aspect)
