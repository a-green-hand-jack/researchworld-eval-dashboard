#!/usr/bin/env python3
"""Check searchable figure labels at placed size, or a region of the built paper."""

import argparse
import math
import re
import subprocess
from pathlib import Path

import pymupdf


# Poppler columns at the end of each pdffonts row: emb sub uni object-ID gen.
FONT_FLAGS = re.compile(r"\b(yes|no)\s+(?:yes|no)\s+(?:yes|no)\s+\d+\s+\d+\s*$")


def inspect_type(pdf, page_number, min_bp, placed_width_bp=None, rect=None):
    """Return smallest first (effective font size in PDF points, visible string)."""
    with pymupdf.open(pdf) as doc:
        if not 1 <= page_number <= len(doc):
            raise ValueError(f"page {page_number} not in PDF with {len(doc)} pages")
        page = doc[page_number - 1]
        clip = pymupdf.Rect(rect) if rect is not None else None
        if clip is not None and (clip.is_empty or not page.rect.contains(clip)):
            raise ValueError(f"rectangle {clip} must be a nonempty region inside {page.rect}")
        if page.rotation:
            raise ValueError("audit expects an unrotated page")
        scale = placed_width_bp / page.rect.width if placed_width_bp is not None else 1
        details = page.get_text("dict", clip=clip, flags=pymupdf.TEXTFLAGS_TEXT)
        sizes = sorted(
            (span["size"] * scale, span["text"])
            for block in details["blocks"]
            for line in block.get("lines", ())
            for span in line["spans"]
            if span["text"].strip()
        )
    if not sizes:
        raise ValueError("no extractable text in region; wrong bounds, or rasterized/outlined text")
    # Small tolerance for PDF serialization/extraction, not a rounding policy.
    short = [(size, text) for size, text in sizes if size < min_bp - 0.01]
    if short:
        labels = ", ".join(f"{size:.3f} bp {text!r}" for size, text in short[:8])
        raise ValueError(f"{len(short)} spans below {min_bp:.2f} bp: {labels}")
    return sizes


def check_embedded_fonts(pdf, page_number):
    result = subprocess.run(
        ["pdffonts", "-f", str(page_number), "-l", str(page_number), str(pdf.resolve())],
        capture_output=True, text=True, check=True,
    )
    rows = [line for line in result.stdout.splitlines()[2:] if line.strip()]
    if not rows:
        raise ValueError("pdffonts found no fonts")
    for row in rows:
        flags = FONT_FLAGS.search(row)
        if not flags or flags[1] != "yes" or re.search(r"\bType\s+3\b", row):
            raise ValueError(f"font is not embedded, is Type 3, or could not be audited: {row}")


def positive(text):
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("expected a finite value greater than zero")
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--min-bp", type=positive, default=8)
    p.add_argument("--page", type=int, default=1, help="1-based page index")
    position = p.add_mutually_exclusive_group()
    position.add_argument("--placed-width-bp", type=positive,
                          help="standalone figure PDF: final includegraphics width in PDF points")
    position.add_argument("--rect", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                          help="bounds in an already-built PDF, measured in bp from the top-left")
    p.add_argument("--check-fonts", action="store_true",
                   help="also require fonts on the whole selected page to be embedded, not Type 3")
    args = p.parse_args()
    try:
        sizes = inspect_type(args.pdf, args.page, args.min_bp, args.placed_width_bp, args.rect)
        if args.check_fonts:
            check_embedded_fonts(args.pdf, args.page)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        p.exit(1, f"{args.pdf}: {error}\n")
    print(f"{args.pdf}, page {args.page}: {len(sizes)} text spans; "
          f"minimum {sizes[0][0]:.3f} bp ({sizes[0][1]!r})")


if __name__ == "__main__":
    main()
