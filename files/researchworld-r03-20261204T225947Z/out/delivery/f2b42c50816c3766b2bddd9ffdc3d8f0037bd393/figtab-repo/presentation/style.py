"""Common styling for native-width, text-preserving result PDFs.

Dimensions and fonts use PDF points (1/72 inch); convert TeX points explicitly.
"""

from collections.abc import Iterator
from contextlib import contextmanager
import math
from pathlib import Path

import matplotlib as mpl
from matplotlib.figure import Figure


# NeurIPS 2026 Main Track. The content floor is our legibility target, not venue law.
TEXTWIDTH_BP = 396.0
CONTENT_FLOOR_TEX_PT = 8.0


def tex_pt_to_bp(points: float) -> float:
    return points * (72 / 72.27)


@contextmanager
def result_style(*, min_font_bp: float) -> Iterator[None]:
    """Style real results; pass the venue/content minimum in PDF points."""
    if not math.isfinite(min_font_bp) or min_font_bp <= 0:
        raise ValueError("min_font_bp must be finite and positive")
    size = math.ceil(min_font_bp + 0.25)  # Headroom, not a substitute for a placement audit.
    with mpl.rc_context(
        {
            "font.family": "DejaVu Sans",
            "font.size": size,
            "axes.labelsize": size,
            "axes.titlesize": size + 1,
            "axes.titleweight": "bold",
            "xtick.labelsize": size,
            "ytick.labelsize": size,
            "legend.fontsize": size,
            "legend.frameon": False,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "axes.axisbelow": True,
            "axes.linewidth": 0.65,
            "grid.color": "#D4D4D4",
            "grid.linewidth": 0.5,
            "savefig.facecolor": "white",
            "savefig.bbox": None,
            "pdf.fonttype": 42,  # Keep selectable text and allow a typesize audit.
            "text.usetex": False,
        }
    ):
        yield


def figure_at_width(width_bp: float, height_bp: float) -> Figure:
    """Allocate fixed geometry; do not resize it with a tight export bbox."""
    if not all(math.isfinite(x) and x > 0 for x in (width_bp, height_bp)):
        raise ValueError("figure dimensions must be finite and positive")
    return Figure(figsize=(width_bp / 72, height_bp / 72), layout="constrained")


def save_pdf(figure: Figure, path: Path) -> None:
    """Write a vector asset at the figure's native dimensions."""
    if path.suffix.lower() != ".pdf":
        raise ValueError("output path must end in .pdf")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, format="pdf", metadata={"CreationDate": None})
