#!/usr/bin/env python3
"""Check the nominal type size of PDF text in a figure, table or placed region.

Pass --placed-width-in to predict figure type size under uniform inclusion scaling.
Omit it for text measured directly in the system-built paper PDF. Coordinates for
--clip are PyMuPDF displayed-page coordinates: PDF points, top left origin, down.
"""

import argparse
import math
from pathlib import Path

import pymupdf

PDF_POINTS_PER_INCH = 72.0
TEX_POINTS_PER_INCH = 72.27
# Account for PDF/PyMuPDF serialization while still detecting real undersizing.
SIZE_TOLERANCE_TEX_PT = 0.02


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive value")
    return number


def audit(path, page_number, clip, placed_width_in, min_tex_pt):
    with pymupdf.open(path) as pdf:
        if not 1 <= page_number <= len(pdf):
            raise ValueError(f"page {page_number} outside 1–{len(pdf)}")
        page = pdf[page_number - 1]
        if page.rotation:
            raise ValueError("normalize page rotation before using this checker")
        rect = pymupdf.Rect(clip) if clip is not None else page.rect
        if (not all(math.isfinite(x) for x in rect) or rect.is_empty
                or not page.rect.contains(rect)):
            raise ValueError(f"invalid clip rectangle {rect} for {page.rect}")
        scale = 1.0 if placed_width_in is None else (
            placed_width_in * PDF_POINTS_PER_INCH / page.rect.width
        )
        points = TEX_POINTS_PER_INCH / PDF_POINTS_PER_INCH * scale
        spans = [(span["size"] * points, span["text"], span["bbox"])
                 for block in page.get_text(
                     "dict", clip=rect,
                     flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES,
                 )["blocks"]
                 if block["type"] == 0
                 for line in block["lines"]
                 for span in line["spans"]
                 if span["text"].strip()]
        if not spans:
            raise ValueError("no extractable text in the region (check clip/fonts)")
        failing = [s for s in spans if s[0] + SIZE_TOLERANCE_TEX_PT < min_tex_pt]
        print(f"{path} p.{page_number}: {len(spans)} text spans; "
              f"smallest {min(s[0] for s in spans):.2f} TeX pt; "
              f"minimum {min_tex_pt:.2f} TeX pt; "
              f"{'FAIL' if failing else 'PASS'} (no visual/overlap check)")
        for size, text, bbox in sorted(failing):
            label = repr(text if len(text) <= 80 else text[:77] + "...")
            print(f"  {size:5.2f} pt   ({bbox[0]:.1f}, {bbox[1]:.1f})   {label}")
        return not failing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="1-based page number")
    parser.add_argument("--clip", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--placed-width-in", type=positive,
                        help="uniformly scale the full source page to this width in inches")
    parser.add_argument("--min-tex-pt", type=positive, required=True,
                        help="minimum type size in TeX points (1 in = 72.27 pt)")
    args = parser.parse_args()
    try:
        ok = audit(args.pdf, args.page, args.clip, args.placed_width_in, args.min_tex_pt)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
