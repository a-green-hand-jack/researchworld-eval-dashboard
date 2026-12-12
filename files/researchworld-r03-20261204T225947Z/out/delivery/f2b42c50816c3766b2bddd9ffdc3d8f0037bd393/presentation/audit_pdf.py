"""Check rendered figure labels or an isolated figure/table region of a paper PDF.

PDF points (bp) are 1/72 inch. TeX points (pt) are 1/72.27 inch.
This check covers extractable text, not contrast, labeling, or visual collisions.
"""

import argparse
import math
from pathlib import Path

import pymupdf


PT_PER_BP = 72.27 / 72
MEASUREMENT_TOLERANCE_PT = 0.02


def text_spans(page, box=None):
    """Return nonblank PDF text spans; never audit images as if they were text."""
    text = page.get_text("dict", clip=box, flags=pymupdf.TEXTFLAGS_TEXT)
    return [
        (span["size"], span["text"])
        for block in text["blocks"]
        for line in block.get("lines", ())
        for span in line["spans"]
        if span["text"].strip()
    ]


def positive_number(raw):
    n = float(raw)
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive value")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--min-tex-pt", required=True, type=positive_number)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--place-width-tex-pt", type=positive_number,
                      help="project final type sizes for a single-page PDF asset")
    mode.add_argument("--page", type=int, help="check actual type sizes on this 1-based page")
    parser.add_argument("--box-bp", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"),
                        help="isolate a region on --page; origin top-left, units in PDF points")
    parser.add_argument("--expect", action="append", default=[],
                        help="require this extractable text substring in the audited region; repeatable")
    args = parser.parse_args(argv)
    if args.box_bp is not None and args.page is None:
        parser.error("--box-bp requires --page")

    with pymupdf.open(args.pdf) as doc:
        if args.page is not None:
            if not 1 <= args.page <= len(doc):
                parser.error(f"page is outside 1..{len(doc)}")
            page = doc[args.page - 1]
            scale = 1.0
        else:
            if len(doc) != 1:
                parser.error("a native figure asset must have one page")
            page = doc[0]
            scale = args.place_width_tex_pt / (page.rect.width * PT_PER_BP)
        box = None
        if args.box_bp is not None:
            box = pymupdf.Rect(args.box_bp)
            if not all(map(math.isfinite, box)) or box.is_empty or not page.rect.contains(box):
                parser.error("box must be a finite, nonempty region within the page")
        spans = text_spans(page, box)

    if not spans:
        print(f"FAIL {args.pdf}: no extractable text in the audited region")
        return 1
    text = " ".join(label for _, label in spans)
    missed = [label for label in args.expect if label not in text]
    placed = [(size * scale * PT_PER_BP, label) for size, label in spans]
    small = [(size, label) for size, label in placed
             if size + MEASUREMENT_TOLERANCE_PT < args.min_tex_pt]
    ok = not small and not missed
    print(f"{'PASS' if ok else 'FAIL'} {args.pdf}: {len(placed)} spans, "
          f"smallest {min(size for size, _ in placed):.2f} TeX pt "
          f"(minimum {args.min_tex_pt:g} TeX pt, placement scale {scale:.4f})")
    for size, label in sorted(set(small)):
        print(f"   {size:.2f} TeX pt: {label!r}")
    for label in missed:
        print(f"   text not found: {label!r}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
