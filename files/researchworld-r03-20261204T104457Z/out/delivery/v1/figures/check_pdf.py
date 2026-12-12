#!/usr/bin/env python3
"""Preflight a one-page vector figure at its intended manuscript width."""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import pymupdf


def check_pdf(path, placed_width_in, min_font_pt):
    if not all(math.isfinite(v) and v > 0 for v in (placed_width_in, min_font_pt)):
        raise ValueError("placed width and minimum font must be finite and positive")
    with pymupdf.open(path) as pdf:
        if len(pdf) != 1:
            raise ValueError(f"{path}: expected a one-page figure")
        page = pdf[0]
        if page.get_images() or not page.get_drawings():
            raise ValueError(f"{path}: expected vector graphic marks without raster artwork")
        spans = [span for block in page.get_text("dict", clip=pymupdf.INFINITE_RECT())["blocks"]
                 if block["type"] == 0 for line in block["lines"] for span in line["spans"]
                 if span["text"].strip()]
        if not spans:
            raise ValueError(f"{path}: no searchable labels")
        scale = placed_width_in * 72 / page.rect.width
        too_small = [(span["text"], span["size"] * scale) for span in spans
                     if span["size"] * scale < min_font_pt - 0.001]
        if too_small:
            details = ", ".join(f"{label!r}: {size:.2f} pt" for label, size in too_small)
            raise ValueError(f"{path}: smaller than {min_font_pt:g} pt at placement: {details}")
        off_page = [span["text"] for span in spans if not page.rect.contains(pymupdf.Rect(span["bbox"]))]
        if off_page:
            raise ValueError(f"{path}: label bounds extend beyond the PDF: {off_page!r}")
        return min(span["size"] * scale for span in spans), len(spans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", type=Path)
    parser.add_argument("--placed-width-in", type=float, required=True)
    parser.add_argument("--min-font-pt", type=float, required=True)
    args = parser.parse_args()
    try:
        smallest, count = check_pdf(args.figure, args.placed_width_in, args.min_font_pt)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{args.figure}: minimum {smallest:.2f} pt across {count} text spans "
          f"at {args.placed_width_in:g} in placement")


if __name__ == "__main__":
    main()
