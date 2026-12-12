"""Shared figure style: one palette, one set of sizes, for every figure of the paper.

Sizes follow the venue (NeurIPS 2026 main track, venue/budget.md): one column, 5.5 in text
block; text inside figures >= 7 pt at printed size (figures are drawn at the width they are
printed at, never rescaled); body font Times (Liberation Serif is metric-compatible).
"""
import matplotlib as mpl

TEXTWIDTH_IN = 5.5
MIN_PT = 7.0

# rule id (as the code names it) -> display name, colour, marker. One identity per rule in every
# figure; colour alone is not relied on (marker shape and the legend order are the second cue).
RULES = ["mean", "zmean", "trimmed", "median", "min", "borda", "plurality", "copeland"]
NAME = {"mean": "Mean", "zmean": "Weighted mean", "trimmed": "Trimmed mean", "median": "Median",
        "min": "Minimum", "borda": "Borda", "plurality": "Win count", "copeland": "Copeland",
        "micro": "Micro mean"}
COLOR = {"mean": "#0072B2", "zmean": "#56B4E9", "trimmed": "#009E73", "median": "#D55E00",
         "min": "#E69F00", "borda": "#CC79A7", "plurality": "#000000", "copeland": "#7F7F7F"}
MARKER = {"mean": "o", "zmean": "P", "trimmed": "h", "median": "^", "min": "v",
          "borda": "s", "plurality": "D", "copeland": "X"}
LINESTYLE = {"mean": "-", "zmean": "--", "trimmed": "-.", "median": "-", "min": "--",
             "borda": "-", "plurality": "--", "copeland": "-."}
INK = "#222222"
MUTED = "#666666"


def apply():
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": MIN_PT + 1, "axes.labelsize": MIN_PT + 1, "axes.titlesize": MIN_PT + 1,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "lines.linewidth": 1.2, "lines.markersize": 4,
        "axes.grid": True, "grid.color": "#E3E3E3", "grid.linewidth": 0.4,
        "axes.axisbelow": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    })
