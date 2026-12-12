"""Check extractable type in a vector display or its placed PDF region.

Standalone figures can be checked at a proposed TeX include width. For the
actual system-built document, visually locate the display and check its
bounding rectangle with --page and --rect. This does not replace checking for
clipping, hidden/missing labels, collisions, or small rasterized text.
"""

import argparse
import sys
from math import isfinite

import pymupdf

TEX_PT_PER_PDF_PT = 72.27 / 72.0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--page", type=int, default=1, help="PDF page (one-based)")
    parser.add_argument("--rect", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                        help="placed display rectangle, in PDF points from the page's top left")
    parser.add_argument("--placed-width-tex-pt", type=float,
                        help="proposed include width for a standalone, uncropped figure")
    parser.add_argument("--floor-tex-pt", type=float, required=True)
    parser.add_argument("--require-text", action="append", default=[],
                        help="text fragment that must be extractable; can be repeated")
    args = parser.parse_args()

    if args.rect and args.placed_width_tex_pt is not None:
        parser.error("use --rect for an already placed region, otherwise --placed-width-tex-pt")
    for n in (args.floor_tex_pt, args.placed_width_tex_pt):
        if n is not None and (not isfinite(n) or n <= 0):
            parser.error("type floor and placed width must be finite and positive")
    if args.rect and not all(map(isfinite, args.rect)):
        parser.error("rectangle coordinates must be finite")

    with pymupdf.open(args.pdf) as doc:
        if not 1 <= args.page <= len(doc):
            parser.error(f"--page must lie in [1, {len(doc)}]")
        page = doc[args.page - 1]
        clip = pymupdf.Rect(args.rect) if args.rect else page.rect
        if clip.is_empty or clip not in page.rect:
            parser.error("rectangle must have positive area and lie within the page")
        scale = 1.0
        if args.placed_width_tex_pt is not None:
            scale = args.placed_width_tex_pt / (page.rect.width * TEX_PT_PER_PDF_PT)
        flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
        spans = [(s["size"] * scale * TEX_PT_PER_PDF_PT, s["text"].strip())
                 for b in page.get_text("dict", clip=clip, flags=flags)["blocks"]
                 for line in b.get("lines", ()) for s in line["spans"] if s["text"].strip()]

    if not spans:
        print("No extractable type in the selected region.", file=sys.stderr)
        return 1
    text = " ".join(t for _, t in spans)
    missing = [t for t in args.require_text if t not in text]
    # PDF extraction uses floating-point font matrices; allow 0.02 pt rounding.
    undersize = [(s, t) for s, t in spans if s < args.floor_tex_pt - 0.02]
    print(f"{args.pdf}:{args.page} — {len(spans)} spans, smallest {min(s for s, _ in spans):.2f} TeX pt, "
          f"floor {args.floor_tex_pt:.2f} TeX pt")
    for s, t in undersize:
        print(f"  undersize: {s:.2f} pt {t!r}", file=sys.stderr)
    for t in missing:
        print(f"  missing text: {t!r}", file=sys.stderr)
    return int(bool(undersize or missing))


if __name__ == "__main__":
    sys.exit(main())
