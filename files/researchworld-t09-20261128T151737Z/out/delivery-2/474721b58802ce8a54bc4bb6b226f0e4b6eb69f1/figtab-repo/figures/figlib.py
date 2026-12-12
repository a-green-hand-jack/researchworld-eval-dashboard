"""Shared style, data access and output checks for every figure and table script.

Conventions (NeurIPS 2026, text block 5.5 x 9 in; venue-repo `venue.md`):
  * figures are drawn at their placed width (5.5 in) and never rescaled in the paper; text >= 7 pt printed;
  * Okabe-Ito palette, plus marker/linestyle redundancy; one fixed style per estimator across all figures;
  * vector PDF, TrueType (Type 42) fonts embedded; savefig without bbox_inches="tight" so the page size is the design size.
Inputs are only the experiment tables `results/tables/*.csv`; override the directory with RESULTS_DIR.
"""
import os
import pathlib
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = pathlib.Path(os.environ.get("RESULTS_DIR", ROOT / "results" / "tables"))
OUT = pathlib.Path(os.environ.get("FIG_OUT", HERE))

WIDTH_IN = 5.5
MIN_PT = 7.0
S_NORM = 2.0      # RMSE normaliser (code README): |direct| + |indirect| = 2

# Okabe-Ito
BLUE, ORANGE, GREEN, PINK, YELLOW, SKY, VERMILION, BLACK = (
    "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#F0E442", "#56B4E9", "#D55E00", "#000000")
GREY = "#7a7a7a"

# fixed look per estimator (colour, marker, linestyle); labels as in the paper
EST = {
    "DM":   dict(label="DM",             color=GREY,      marker="v", ls=":"),
    "L":    dict(label="REG-L",          color=BLUE,      marker="o", ls="-"),
    "Q":    dict(label="REG-Q",          color=SKY,       marker="^", ls="-."),
    "G":    dict(label="REG-G",          color=PINK,      marker="P", ls=(0, (3, 1, 1, 1))),
    "O":    dict(label="REG-O",          color=GREEN,     marker="D", ls="--"),
    "HJ0":  dict(label="Hájek (strict)", color=VERMILION, marker="s", ls="-"),
    "HJ10": dict(label=r"Hájek ($\kappa'$=0.10)", color=ORANGE, marker="s", ls="--"),
    "HJ25": dict(label=r"Hájek ($\kappa'$=0.25)", color=BLACK, marker="s", ls="-."),
}


def apply_style():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.minor.size": 1.5, "ytick.minor.size": 1.5,
        "lines.linewidth": 1.1, "lines.markersize": 3.5, "legend.frameon": False,
        "legend.handlelength": 1.6, "legend.handletextpad": 0.4, "legend.columnspacing": 0.9,
        "legend.borderaxespad": 0.2, "legend.labelspacing": 0.25,
        "axes.spines.top": False, "axes.spines.right": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300, "figure.dpi": 160,
        "figure.constrained_layout.use": True,
        "figure.constrained_layout.w_pad": 0.03, "figure.constrained_layout.h_pad": 0.03,
        "figure.constrained_layout.wspace": 0.05, "figure.constrained_layout.hspace": 0.05,
    })


def table(name):
    return pd.read_csv(RESULTS / f"{name}.csv")


def panel_label(ax, s, x=-0.02, y=1.02):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=MIN_PT, fontweight="bold", ha="right", va="bottom")


def save(fig, name, max_h_in=None):
    """Write figures/<name>.pdf at the design size and fail if a text is below MIN_PT or the figure exceeds the height cap."""
    w, h = fig.get_size_inches()
    assert abs(w - WIDTH_IN) < 1e-6, (name, w)
    if max_h_in is not None:
        assert h <= max_h_in + 1e-6, (name, "height", h, ">", max_h_in)
    fig.canvas.draw()
    small = sorted({(round(t.get_fontsize(), 2), t.get_text()[:30]) for t in fig.findobj(mpl.text.Text)
                    if t.get_visible() and t.get_text().strip() and t.get_fontsize() < MIN_PT - 1e-6})
    assert not small, (name, "text below %.1f pt" % MIN_PT, small)
    path = OUT / f"{name}.pdf"
    fig.savefig(path, format="pdf")
    print("wrote", path, "size %.2f x %.2f in" % (w, h))
    return path


def new_fig(height_in, **kw):
    return plt.figure(figsize=(WIDTH_IN, height_in), **kw)
