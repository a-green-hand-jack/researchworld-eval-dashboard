"""Shared figure style: sizes come from venue.json, never from the screen.

Figures are drawn at the width they are placed at (`\\includegraphics[width=\\textwidth]`
or a fraction of it), so a font of N pt in the PDF is N pt on the page.
"""
import json
from pathlib import Path

import matplotlib as mpl

HERE = Path(__file__).parent
VENUE = json.loads((HERE / "venue.json").read_text())
TEXT_W = VENUE["text_width_in"]
MIN_PT = VENUE["min_type_pt"]
PT = VENUE.get("preferred_pt", MIN_PT)  # size used for text, ticks and legends

# Okabe-Ito: colour-blind safe; every identity is also carried by marker/linestyle or a label.
OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73", "verm": "#D55E00",
      "sky": "#56B4E9", "purple": "#CC79A7", "yellow": "#F0E442", "black": "#000000"}
INK = "#222222"
MUTED = "#6b6b6b"
GRID = "#e4e4e4"

# fixed identity -> style, never cycled or reassigned by rank
# primary pre-stated conclusions (Brief): (measure, k, threshold) -> style
PRIMARY = {
    ("top1_agree", 1, 0.95): dict(color=OI["blue"], ls="-", marker="o", label="top-1 equal (bar 0.95)"),
    ("jaccard_k", 3, 0.8): dict(color=OI["verm"], ls="--", marker="s", label="top-3 Jaccard (bar 0.8)"),
}
PASS_BAR = 0.90   # share of non-tied instances that must clear the per-instance bar
PRIMARY_STRATUM = "non_tied@0.05"
ARM_NAMES = {
    "A_K": "Kernel SHAP default",
    "A_P": "Permutation default",
    "B": "Kernel, paired, no L1",
    "D": "antithetic permutation",
}
MODEL_ORDER = ["LR", "RF", "GBDT", "MLP", "SVM"]


def apply():
    mpl.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,  # TrueType, embedded
        "ps.fonttype": 42,
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "font.size": PT,
        "axes.titlesize": PT,
        "axes.labelsize": PT,
        "xtick.labelsize": PT,
        "ytick.labelsize": PT,
        "legend.fontsize": PT,
        "figure.titlesize": PT,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "axes.axisbelow": True,
        "lines.linewidth": 1.2,
        "lines.markersize": 3.5,
        "legend.frameon": False,
        "savefig.bbox": "standard",
    })


MODEL_COLOR = {"LR": OI["blue"], "RF": OI["green"], "GBDT": OI["orange"], "MLP": OI["verm"],
               "SVM": OI["purple"]}   # a model keeps its colour in every figure
MODEL_MARK = {"LR": "o", "RF": "s", "GBDT": "^", "MLP": "D", "SVM": "v"}


def plain_log_axis(axis, numticks=4):
    """Log axis with plain decimal tick text (mathtext exponents print below the type floor)."""
    from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator

    def fmt(v, _):
        if v >= 1e6:
            return f"{v / 1e6:g}M"
        if v >= 1e3:
            return f"{v / 1e3:g}k"
        return f"{v:g}"
    axis.set_major_locator(LogLocator(base=10, numticks=numticks))
    axis.set_major_formatter(FuncFormatter(fmt))
    axis.set_minor_locator(NullLocator())


# dimension of each dataset after preprocessing (facts of the data, Outline sec. 3b)
DATASET_D = {"German": 20, "Pima": 8, "GMSC": 10, "ACSIncome": 10, "ACSPublicCoverage": 18}


def dataset_d():
    return DATASET_D


# row labels where the full name is too long for a rotated axis label
SHORT = {"ACSPublicCoverage": "ACSPubCov"}
