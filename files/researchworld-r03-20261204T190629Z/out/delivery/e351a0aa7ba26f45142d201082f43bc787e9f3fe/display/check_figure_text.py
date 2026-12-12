#!/usr/bin/env python3
"""Audit embedded PDF figure text at its physical width in a TeX document."""

import argparse
import math
from pathlib import Path

import pymupdf

# TeX uses 72.27 pt/in; the PDF coordinate system uses 72 bp/in.
TEX_PER_PDF = 72.27 / 72.0


def audit(path: Path, placement: float | None, minimum: float) -> tuple[float, float, int, list[str]]:
    """Return smallest placed text (TeX pt), placed width, span count, and failures."""
    if not math.isfinite(minimum) or minimum <= 0:
        raise ValueError("minimum text size must be positive and finite")
    if placement is not None and (not math.isfinite(placement) or placement <= 0):
        raise ValueError("placed width must be positive and finite")

    with pymupdf.open(path) as doc:
        if not doc.is_pdf or len(doc) != 1:
            raise ValueError("expected a single-page PDF figure")
        page = doc[0]
        media = page.mediabox
        if page.rotation or page.cropbox != media:
            raise ValueError("expected an unrotated figure with identical media and crop boxes")
        fig_rect = page.rect
        natural_width = fig_rect.width * TEX_PER_PDF
        width = natural_width if placement is None else placement
        scale = width / natural_width
        spans = [s for b in page.get_text("dict", clip=pymupdf.INFINITE_RECT(),
                                         flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]
                 if b["type"] == 0 for line in b["lines"] for s in line["spans"] if s["text"].strip()]
        if not spans:
            raise ValueError("figure has no extractable text; export text with embedded fonts")

    # Typical font metrics and PDF coordinates vary at sub-centipoint precision.
    safe_rect = fig_rect + pymupdf.Rect(-0.25, -0.25, 0.25, 0.25)
    problems = []
    placed_sizes = []
    for s in spans:
        placed_size = s["size"] * TEX_PER_PDF * scale
        placed_sizes.append(placed_size)
        if placed_size + 0.01 < minimum:
            problems.append(f"{s['text']!r}: {placed_size:.2f} TeX pt < {minimum:.2f} TeX pt")
        if not safe_rect.contains(pymupdf.Rect(s["bbox"])):
            problems.append(f"{s['text']!r}: text bounds extend beyond the figure")
    return min(placed_sizes), width, len(spans), problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, nargs="+")
    parser.add_argument("--placed-width-tex-pt", type=float, help="final LaTeX width; omit for natural width")
    parser.add_argument("--min-tex-pt", type=float, required=True)
    args = parser.parse_args()
    status = 0
    for path in args.pdf:
        try:
            smallest, width, n, problems = audit(path, args.placed_width_tex_pt, args.min_tex_pt)
        except (ValueError, RuntimeError) as exc:
            print(f"{path}: {exc}")
            status = 1
            continue
        print(f"{path}: {n} text spans; smallest {smallest:.2f} TeX pt at {width:.2f} TeX pt width")
        for problem in problems:
            print(f"  {problem}")
        status |= bool(problems)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
