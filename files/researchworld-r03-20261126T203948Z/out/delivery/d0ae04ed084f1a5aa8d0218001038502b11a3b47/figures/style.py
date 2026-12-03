"""Shared figure style: one place for width, type size and colours.

WIDTH_IN and MIN_PT are the venue's values (venue-repo#3: NeurIPS 2026 single column, 5.5 in, floats full width,
figure text >= 7 pt at placed size, no Type 3 fonts, panels <= 2.7 in side by side). Figures are saved at the width the document places
them at, so LaTeX must include them without scaling.
"""
import math

import matplotlib as mpl

WIDTH_IN = 5.5      # NeurIPS 2026 text width, inches (venue-repo#3)
MIN_PT = 7.0        # smallest type size anywhere in a figure

# Okabe-Ito, colour-blind safe; fixed assignment per entity, never per rank
COL = {
    "blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
    "vermillion": "#D55E00", "sky": "#56B4E9", "purple": "#CC79A7",
    "yellow": "#F0E442", "black": "#000000", "grey": "#7F7F7F",
}
INK = "#222222"
LIGHT = "#D9D9D9"


class _PlainLog(mpl.ticker.LogFormatter):
    # decade labels as plain numbers: mathtext exponents would print below the type floor
    def __call__(self, x, pos=None):
        if x <= 0 or abs(math.log10(x) - round(math.log10(x))) > 1e-6:
            return ""
        return f"{x:g}"


def apply():
    mpl.scale.LogFormatterSciNotation = _PlainLog
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix",
        "font.size": MIN_PT + 1, "axes.labelsize": MIN_PT + 1,
        "axes.titlesize": MIN_PT + 1, "legend.fontsize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })
