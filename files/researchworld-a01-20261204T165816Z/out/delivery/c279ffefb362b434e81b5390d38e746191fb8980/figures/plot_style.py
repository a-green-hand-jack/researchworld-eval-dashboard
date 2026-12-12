"""Shared PDF plotting conventions for the NeurIPS full-text-width column."""

from pathlib import Path

from matplotlib import rc_context

TEXT_WIDTH_IN = 5.5
FONT_SIZE_BP = 9.25  # PDF points (72 per inch); slightly above 9 TeX pt at 1:1.
RULE_ORDER = ("mean", "median", "borda")
RULE_LABELS = {"mean": "Mean", "median": "Median", "borda": "Borda"}
# Use dark colors on white, plus independent dash patterns for grayscale.
_STYLES = {
    "mean": dict(color="#005a8d", linestyle="-", linewidth=1.65),
    "median": dict(color="#973800", linestyle=(0, (4.5, 2.4)), linewidth=1.7),
    "borda": dict(color="#5c3577", linestyle=(0, (1.25, 2.1)), linewidth=1.85),
}


def rule_style(rule):
    """Return keyword arguments for one rule without sharing mutable state."""
    return {"label": RULE_LABELS[rule], **_STYLES[rule]}


def publication_style():
    """Use as a context manager around figure construction, layout, and export."""
    return rc_context({
        "font.family": "DejaVu Sans",
        "font.size": FONT_SIZE_BP,
        "axes.titlesize": 10.25,
        "axes.titleweight": "bold",
        "axes.labelsize": FONT_SIZE_BP,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.linewidth": 0.7,
        "axes.labelpad": 4,
        "xtick.labelsize": FONT_SIZE_BP,
        "ytick.labelsize": FONT_SIZE_BP,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "legend.fontsize": FONT_SIZE_BP,
        "legend.title_fontsize": FONT_SIZE_BP,
        "legend.frameon": False,
        "legend.handlelength": 2.6,
        "axes.axisbelow": True,
        "grid.color": "#d2d2d2",
        "grid.linewidth": 0.5,
        "figure.figsize": (TEXT_WIDTH_IN, 2.45),
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.bbox": None,
        "text.usetex": False,
    })


def save_pdf(figure, path, *, title):
    """Save full-canvas vector PDF at inclusion width; omit build timestamps."""
    if abs(figure.get_figwidth() - TEXT_WIDTH_IN) > 1e-6:
        raise ValueError(f"{path}: PDF width must be {TEXT_WIDTH_IN} in")
    path = Path(path)
    if path.suffix != ".pdf":
        raise ValueError(f"expected .pdf output; got {path}")
    figure.savefig(path, format="pdf", bbox_inches=None,
                   metadata={"Title": title, "CreationDate": None, "ModDate": None})
