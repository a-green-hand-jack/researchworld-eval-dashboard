"""Shared PDF rendering conventions; dimensions at intended placement, in PDF points."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.text import Text

BP_PER_IN = 72.0
TEX_PT_PER_IN = 72.27


def placed_minimum_bp(min_type_tex_pt: float, native_width_bp: float, placed_width_tex_pt: float) -> float:
    """Return the minimum native font size before a PDF is included in TeX."""
    if min(min_type_tex_pt, native_width_bp, placed_width_tex_pt) <= 0:
        raise ValueError("Widths and minimum type must be positive")
    return min_type_tex_pt * native_width_bp / placed_width_tex_pt


@contextmanager
def print_style(min_type_tex_pt: float):
    """Set all generated text at least 0.25 TeX pt above the native minimum."""
    if not 5 <= min_type_tex_pt <= 18:
        raise ValueError("Minimum type must be 5–18 TeX pt")
    font_bp = (min_type_tex_pt + 0.25) * BP_PER_IN / TEX_PT_PER_IN
    with matplotlib.rc_context({
        "font.family": "DejaVu Sans",
        "font.size": font_bp,
        "axes.titlesize": font_bp,
        "axes.titleweight": "bold",
        "axes.labelsize": font_bp,
        "xtick.labelsize": font_bp,
        "ytick.labelsize": font_bp,
        "legend.fontsize": font_bp,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "text.parse_math": False,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "savefig.bbox": None,
    }):
        yield font_bp


def check_text_inside(figure):
    """Reject clipped labels and return their extents for layout checks."""
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    boxes = []
    canvas = figure.bbox
    for text in figure.findobj(match=Text):
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer)
        if box.width == 0 or box.height == 0:
            continue
        if not all(canvas.contains(x, y) for x, y in (box.p0, box.p1)):
            raise ValueError(f"Label outside native canvas: {text.get_text()!r}")
        boxes.append((text.get_text(), box))
    return boxes


def check_text_overlap(boxes):
    """Reject overlaps between visible label boxes (subpixel tolerance)."""
    for i, (one, a) in enumerate(boxes):
        for two, b in boxes[i + 1:]:
            if min(a.x1, b.x1) - max(a.x0, b.x0) < 0.5:
                continue
            if min(a.y1, b.y1) - max(a.y0, b.y0) < 0.5:
                continue
            raise ValueError(f"Text overlaps at native width: {one!r} and {two!r}")


def save_pdf(figure, output: Path, title: str) -> None:
    if output.suffix.lower() != ".pdf":
        raise ValueError("The figure output must be a vector PDF")
    check_text_overlap(check_text_inside(figure))
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, metadata={"Title": title, "CreationDate": None, "ModDate": None})
