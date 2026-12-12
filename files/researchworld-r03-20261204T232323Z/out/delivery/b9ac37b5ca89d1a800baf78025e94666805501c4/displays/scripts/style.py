"""Vector artwork defaults for the NeurIPS 2026 one-column layout."""

from contextlib import contextmanager
from pathlib import Path

import matplotlib as mpl


TEXT_WIDTH_IN = 5.5
TEXT_WIDTH_BP = TEXT_WIDTH_IN * 72
MINIMUM_TEX_PT = 8.0  # venue role's recommended legibility floor, not an official plot-size rule

BLUE = "#0072B2"
VERMILION = "#B34700"
INK = "#212121"
GRAY = "#616161"
PALE = "#EAEAEA"


@contextmanager
def plot_style():
    """Use embedded TrueType and leave sizes readable at authored width."""
    with mpl.rc_context({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.labelsize": 10,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GRAY,
        "axes.labelcolor": INK,
        "axes.linewidth": 0.7,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "legend.frameon": False,
        "lines.linewidth": 1.25,
        "lines.markersize": 4.2,
        "figure.constrained_layout.use": True,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "standard",
        "savefig.transparent": False,
    }):
        yield


def save_pdf(figure, output: Path) -> None:
    """Do not tight-crop, which changes the width used to compute placed type."""
    if output.suffix != ".pdf":
        raise ValueError(f"expected a .pdf output, got {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, format="pdf", metadata={"CreationDate": None, "ModDate": None})
