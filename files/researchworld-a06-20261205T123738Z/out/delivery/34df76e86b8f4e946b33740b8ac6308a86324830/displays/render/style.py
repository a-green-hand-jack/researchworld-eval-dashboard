"""Common visual settings for ICML 2027 figure assets (not manuscript layout)."""

from pathlib import Path
import tempfile

import matplotlib as mpl
from matplotlib.figure import Figure

# Pages in the stock venue template use 3.25 in per column and 6.75 in overall.
FIGURE_WIDTH_IN = {"column": 3.25, "wide": 6.75}
# PGF font sizes are TeX points. Allow slight margin for PDF size rounding.
LABEL_PT = 9.2

# Dark, distinct series colors. Pair color with markers/linestyles in each plot.
INK = "#202020"
BLUE = "#00557e"
ORANGE = "#9e3d00"
GREEN = "#006347"
PURPLE = "#755277"


def icml_style():
    """Use with all artist creation and saving inside the context."""
    return mpl.rc_context({
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": False,
        # Type 1 fonts with Unicode maps instead of rasterized/outlines-as-text.
        "pgf.preamble": r"\usepackage{mathptmx}\input{glyphtounicode}\pdfgentounicode=1",
        "font.family": "serif",
        "font.size": LABEL_PT,
        "axes.labelsize": LABEL_PT,
        "axes.titlesize": LABEL_PT,
        "xtick.labelsize": LABEL_PT,
        "ytick.labelsize": LABEL_PT,
        "legend.fontsize": LABEL_PT,
        "legend.title_fontsize": LABEL_PT,
        "text.color": INK,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.minor.width": 0.55,
        "ytick.minor.width": 0.55,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": 1.1,
        "lines.markeredgewidth": 0.6,
        "patch.linewidth": 0.6,
        "legend.frameon": False,
        "legend.handlelength": 1.65,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.transparent": False,
        "savefig.bbox": None,
    })


def display_figure(width_class, height_in):
    """Create a plot at its intended final width; do not crop to tight bounds."""
    return Figure(figsize=(FIGURE_WIDTH_IN[width_class], height_in), layout="constrained")


def write_vector_pdf(figure, path):
    """Build a standalone vector asset with pdflatex via the PGF backend.

    Set SOURCE_DATE_EPOCH and FORCE_SOURCE_DATE in the regeneration command for
    deterministic metadata. This does not compile the manuscript.
    """
    path = Path(path)
    if path.suffix != ".pdf":
        raise ValueError(f"expected a .pdf destination, got {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp_dir:
        tmp_path = Path(tmp_dir) / path.name
        figure.savefig(tmp_path, backend="pgf", format="pdf", bbox_inches=None)
        tmp_path.replace(path)
