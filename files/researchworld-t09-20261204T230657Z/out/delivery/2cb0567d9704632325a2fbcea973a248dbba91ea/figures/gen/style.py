"""Shared look of every figure: one colour per estimator/feature map across the paper,
sizes set for the width the figure is printed at (never rescaled in LaTeX).

WIDTH_IN / MIN_PT are venue inputs. Defaults are placeholders until venue-repo fixes them;
override with FIGTAB_WIDTH_IN and FIGTAB_MIN_PT (set in the paper's build)."""
import os
import matplotlib as mpl

WIDTH_IN = float(os.environ.get("FIGTAB_WIDTH_IN", 5.5))   # full text width, inches
MIN_PT = float(os.environ.get("FIGTAB_MIN_PT", 8.0))       # smallest type printed

# Okabe-Ito (colour-blind safe); each name is used for the same thing in every figure.
COLOR = {
    "fraction": "#0072B2", "count": "#D55E00", "both": "#009E73",
    "interacted": "#CC79A7", "two_hop": "#E69F00", "count_demeaned": "#56B4E9",
    "dm": "#7F7F7F", "hajek": "#000000", "oracle": "#000000",
}
MARK = {"fraction": "o", "count": "s", "both": "^", "interacted": "D",
        "two_hop": "v", "count_demeaned": "P"}


def apply():
    mpl.rcParams.update({
        "font.family": "sans-serif", "font.size": MIN_PT + 0.5,
        "axes.labelsize": MIN_PT + 0.5, "axes.titlesize": MIN_PT + 0.5,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT,
        "legend.fontsize": MIN_PT, "figure.titlesize": MIN_PT + 1,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.4, "lines.markersize": 4,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "standard",
        "figure.dpi": 150,
    })


def panel_label(ax, s):
    ax.text(-0.02, 1.04, s, transform=ax.transAxes, fontsize=MIN_PT + 1.5,
            fontweight="bold", va="bottom", ha="right")
