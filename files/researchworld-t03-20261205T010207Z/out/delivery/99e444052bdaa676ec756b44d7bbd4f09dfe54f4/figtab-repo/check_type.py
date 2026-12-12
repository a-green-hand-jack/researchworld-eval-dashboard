"""Measure embedded label/table type on a PDF page or a selected rectangle."""

from __future__ import annotations

import argparse
from pathlib import Path

import pymupdf

BP_TO_TEX_PT = 72.27 / 72.0


def embedded_text(page, area=None):
    """Yield legible span text, final type size in TeX points, and PDF coordinates."""
    flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    for block in page.get_text("dict", flags=flags, clip=area)["blocks"]:
        for line in block.get("lines", ()):
            for span in line["spans"]:
                if span["text"].strip():
                    yield span["text"], float(span["size"]) * BP_TO_TEX_PT, span["bbox"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="1-based page number")
    parser.add_argument("--rect", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"),
                        help="Inspect only this rectangle (PDF pt, top-left origin)")
    parser.add_argument("--min-type-tex-pt", type=float, required=True)
    args = parser.parse_args()
    if args.min_type_tex_pt <= 0:
        parser.error("Minimum type must be positive")
    rect = pymupdf.Rect(*args.rect) if args.rect else None
    if rect is not None and (rect.is_empty or rect.is_infinite):
        parser.error("Rectangle must be finite and nonempty")
    with pymupdf.open(args.pdf) as pdf:
        if not 1 <= args.page <= len(pdf):
            parser.error("Page number outside input PDF")
        page = pdf[args.page - 1]
        spans = list(embedded_text(page, rect))
    if not spans:
        parser.exit(1, "No embedded text; cannot verify type size in selected area\n")
    print(f"{args.pdf}, p. {args.page}: {len(spans)} spans; minimum {min(s[1] for s in spans):.2f} TeX pt")
    violations = [(text, size, box) for text, size, box in spans if size + 0.01 < args.min_type_tex_pt]
    for text, size, box in violations:
        print(f"  {size:.2f} TeX pt at ({box[0]:.1f}, {box[1]:.1f}): {text}")
    if violations:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
