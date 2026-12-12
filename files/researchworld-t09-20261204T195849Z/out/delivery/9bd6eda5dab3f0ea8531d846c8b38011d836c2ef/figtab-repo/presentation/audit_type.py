#!/usr/bin/env python3
"""Audit selectable type in a PDF asset or a region of the system-built paper.

This does not build the paper. Coordinates are top-left PDF points (1/72 in),
while the width and font-size requirements use TeX points (1/72.27 in).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import pymupdf

TEX_PT_PER_INCH = 72.27
PDF_PT_PER_INCH = 72.0


@dataclass(frozen=True)
class TextSpan:
    text: str
    font: str
    size_tex_pt: float
    bbox: tuple[float, float, float, float]


def read_spans(page: pymupdf.Page, *, region: pymupdf.Rect, scale: float) -> list[TextSpan]:
    # Avoid image extraction; non-selectable letters must be caught by expected
    # labels and visual inspection, not treated as automatically compliant.
    blocks = page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES, clip=region)[
        "blocks"
    ]
    return [
        TextSpan(s["text"].strip(), s["font"], s["size"] * scale * TEX_PT_PER_INCH / PDF_PT_PER_INCH, tuple(s["bbox"]))
        for b in blocks
        if b["type"] == 0
        for line in b["lines"]
        for s in line["spans"]
        if s["text"].strip()
    ]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="1-indexed; default: 1")
    parser.add_argument("--min-tex-pt", type=float, required=True, help="venue minimum at final placement")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--asset-width-tex-pt", type=float, help="uniform placement width of the whole asset")
    target.add_argument("--region", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"), help="placed paper region")
    parser.add_argument("--expect", action="append", required=True, help="selectable text label to find (repeatable)")
    parser.add_argument("--all", action="store_true", help="list every extracted text span")
    args = parser.parse_args()
    for key in ("min_tex_pt", "asset_width_tex_pt"):
        value = getattr(args, key)
        if value is not None and not (isfinite(value) and value > 0):
            parser.error(f"--{key.replace('_', '-')} must be finite and positive")
    if args.page < 1 or (args.region and not all(map(isfinite, args.region))):
        parser.error("invalid page or region coordinates")
    if any(not s.strip() for s in args.expect):
        parser.error("--expect labels must be nonempty")
    return args


def main() -> int:
    args = parse_args()
    with pymupdf.open(args.pdf) as doc:
        if not doc.is_pdf or args.page > len(doc):
            raise SystemExit(f"{args.pdf}: expected a PDF with at least {args.page} page(s)")
        page = doc[args.page - 1]
        if page.rotation:
            raise SystemExit(f"{args.pdf}: expected an unrotated page; rotated text on that page is supported")
        if args.region:
            region = pymupdf.Rect(args.region)
            scale = 1.0
        else:
            region = page.rect
            scale = args.asset_width_tex_pt / TEX_PT_PER_INCH * PDF_PT_PER_INCH / page.rect.width
        if region.is_empty or not page.rect.contains(region):
            raise SystemExit(f"{args.pdf}: audit region must be nonempty and wholly inside page {args.page}")
        spans = read_spans(page, region=region, scale=scale)
        full_text = " ".join(page.get_text("text", clip=region).split())

    if not spans:
        raise SystemExit(f"{args.pdf}: no selectable spans in audit region")
    missing = [label for label in args.expect if " ".join(label.split()) not in full_text]
    if missing:
        print(f"Expected label(s) not found in audit region: {missing!r}")
    # At most one thousandth of a TeX point for PDF matrix roundoff only.
    failures = [s for s in spans if s.size_tex_pt + 0.001 < args.min_tex_pt]
    print(
        f"{args.pdf} p.{args.page}: {len(spans)} spans, min {min(s.size_tex_pt for s in spans):.3f} TeX pt "
        f"(required {args.min_tex_pt:.3f}), {len(failures)} below minimum"
    )
    for s in sorted(spans if args.all else failures, key=lambda item: item.size_tex_pt):
        coordinates = ", ".join(f"{coord:.1f}" for coord in s.bbox)
        print(f"  {s.size_tex_pt:6.3f} TeX pt  {s.font:24}  [{coordinates}]  {s.text!r}")
    return int(bool(failures or missing))


if __name__ == "__main__":
    raise SystemExit(main())
