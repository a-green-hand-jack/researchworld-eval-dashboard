"""Check delivered vector assets at a specified untrimmed placement width."""

from __future__ import annotations

import argparse
from pathlib import Path

import pymupdf

from vector import ICML_FULL_WIDTH, TARGET_MIN_FONT_BP


def audit(path: Path, placed_width_in: float) -> tuple[float, float]:
    tolerance = 0.003  # PDF decimal/engine rounding, not a reduction in the type target
    with pymupdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError(f"{path}: expected a one-page figure")
        page = doc[0]
        if page.get_image_info():
            raise ValueError(f"{path}: raster image in expected vector export")
        fonts = page.get_fonts()
        if not fonts or any(f[2] != "Type1" or not doc.extract_font(f[0])[-1] for f in fonts):
            raise ValueError(f"{path}: expected embedded Type 1 text fonts")
        spans = [s for block in page.get_text("dict")["blocks"]
                 for line in block["lines"] for s in line["spans"]]
        if not spans or any(not page.rect.contains(pymupdf.Rect(s["bbox"])) for s in spans):
            raise ValueError(f"{path}: absent or out-of-page text")
        widths = [d["width"] for d in page.get_drawings() if d["width"] is not None]
        # Both point size and line width scale linearly under width placement.
        scale = placed_width_in * 72 / page.rect.width
        text_min = scale * min(s["size"] for s in spans)
        line_min = scale * min(widths)
        if text_min < TARGET_MIN_FONT_BP - tolerance or line_min < 0.5 - tolerance:
            raise ValueError(f"{path}: placed type {text_min:.3f} or stroke {line_min:.3f} too small")
        return text_min, line_min


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", nargs="+", type=Path)
    ap.add_argument("--placed-width-in", type=float, default=ICML_FULL_WIDTH)
    opts = ap.parse_args()
    for path in opts.pdf:
        text, stroke = audit(path, opts.placed_width_in)
        print(f"{path}: min placed text {text:.3f} pt; stroke {stroke:.3f} pt")


if __name__ == "__main__":
    main()
