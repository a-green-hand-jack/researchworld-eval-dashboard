"""Check vector figure text at its physical placement size in the paper.

For a built paper, restrict the check to a figure/table using --page and --clip.
Coordinates are PDF points from the upper-left in PyMuPDF's page coordinates.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import pymupdf


def check_page(page: pymupdf.Page, width_in: float | None, min_pt: float,
               clip: pymupdf.Rect | None = None, *, require_type1: bool = False) -> dict:
    bounds = page.rect if clip is None else clip
    if not bounds.is_valid or bounds.is_empty or not page.rect.contains(bounds):
        raise ValueError(f"clip {bounds} is not a nonempty region of {page.rect}")
    scale = 1.0 if width_in is None else (72 * width_in) / bounds.width
    spans = [
        span
        for block in page.get_text("dict", clip=clip, flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]
        for line in block["lines"]
        for span in line["spans"]
        if span["text"].strip()
    ]
    sizes = [scale * span["size"] for span in spans]
    undersized = [
        {"text": span["text"], "placed_pt": round(size, 3), "xy": span["origin"]}
        for span, size in zip(spans, sizes, strict=True)
        if size + .015 < min_pt  # PDF/TeX numerical tolerance, not a style exception
    ]
    defective_fonts = []
    if require_type1:
        for xref, _fmt, kind, name, *_ in page.get_fonts():
            if kind != "Type1" or not page.parent.extract_font(xref)[3]:
                defective_fonts.append({"name": name, "type": kind})
    return {
        "page": page.number + 1,
        "placed_width_in": bounds.width * scale / 72,
        "text_spans": len(spans),
        "minimum_placed_pt": round(min(sizes), 3) if sizes else None,
        "undersized": undersized,
        "non_embedded_type1_fonts": defective_fonts,
        "ok": bool(spans) and not undersized and not defective_fonts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="one-based page number")
    parser.add_argument("--clip", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--width-in", type=float, help="if omitted, check PDF at natural size")
    parser.add_argument("--min-pt", type=float, required=True, help="minimum in PDF points (1/72 inch)")
    parser.add_argument("--require-type1", action="store_true", help="require all page fonts to be embedded Type 1")
    args = parser.parse_args()
    for value in (args.width_in, args.min_pt):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error("size and width must be finite and positive")
    with pymupdf.open(args.pdf) as doc:
        if not 1 <= args.page <= len(doc):
            parser.error("page does not exist")
        clip = None if args.clip is None else pymupdf.Rect(args.clip)
        info = check_page(doc[args.page - 1], args.width_in, args.min_pt, clip,
                          require_type1=args.require_type1)
    print(json.dumps(info, indent=2))
    raise SystemExit(0 if info["ok"] else 1)


if __name__ == "__main__":
    main()
