"""Physical page sizing and readability checks for vector evidence exhibits."""
from pathlib import Path

import pymupdf
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.text import Text


STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.labelsize": 9.5,
    "axes.titlesize": 9.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 9.5,
    "pdf.fonttype": 42,  # Searchable, embedded vector text.
    "pdf.compression": 9,
    "axes.spines.left": False,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "axes.linewidth": 0.55,
    "xtick.major.width": 0.55,
    "xtick.major.size": 2.8,
    "savefig.facecolor": "white",
}


def save_vector(fig, output: Path, *, placement_in: float, min_type_pt: float) -> float:
    """Write a PDF without auto-cropping; check actual glyph size at placement.

    placement_in must be from the manuscript, not the asset bounding box.
    min_type_pt is in PDF points (1/72 inch), not TeX points (1/72.27 inch).
    """
    if output.suffix != ".pdf" or not (placement_in > 0 and min_type_pt > 0):
        raise ValueError("Need a vector PDF output, positive placement and minimum type size")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    canvas = fig.bbox
    for label in fig.findobj(Text):
        if not label.get_visible() or not label.get_text().strip():
            continue
        bbox = label.get_window_extent(renderer)
        if not (canvas.contains(*bbox.p0) and canvas.contains(*bbox.p1)):
            raise ValueError(f"Text outside the figure canvas: {label.get_text()!r}")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, metadata={"CreationDate": None, "ModDate": None})
    return min_pdf_text_size(output, placement_in=placement_in, min_type_pt=min_type_pt)


def min_pdf_text_size(pdf: Path, *, placement_in: float, min_type_pt: float) -> float:
    """Check an embedded figure PDF; not a substitute for reading the built paper."""
    with pymupdf.open(pdf) as doc:
        if len(doc) != 1:
            raise ValueError(f"Expected a single-page exhibit: {pdf}")
        page = doc[0]
        scale = placement_in * 72 / page.rect.width
        spans = [span for block in page.get_text("dict")["blocks"]
                 for line in block.get("lines", []) for span in line["spans"]
                 if span["text"].strip()]
        if not spans:
            raise ValueError(f"No extractable text in {pdf}")
        small = min(spans, key=lambda span: span["size"])
        size = small["size"] * scale
        if size < min_type_pt - 0.02:
            raise ValueError(f"{pdf}: {small['text']!r} is {size:.2f} pt at placement; "
                             f"minimum is {min_type_pt:.2f} pt")
        return size
