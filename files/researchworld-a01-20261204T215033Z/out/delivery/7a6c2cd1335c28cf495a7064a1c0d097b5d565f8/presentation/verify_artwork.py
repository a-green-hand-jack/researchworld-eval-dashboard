#!/usr/bin/env python3
"""Check vector-figure text and fonts at the intended LaTeX placement width."""

import argparse
from pathlib import Path

import pymupdf


def check_artwork(path, placed_width_bp, min_bp):
    with pymupdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError(f"{path}: a figure asset must have one page")
        page = doc[0]
        if page.rotation != 0 or page.get_images():
            raise ValueError(f"{path}: expected a non-rotated vector plot with no image objects")
        factor = placed_width_bp / page.rect.width
        sizes = [s["size"] * factor for b in page.get_text("dict")["blocks"]
                 if b["type"] == 0 for line in b["lines"] for s in line["spans"] if s["text"].strip()]
        fonts = page.get_fonts(full=True)
        if not sizes or not fonts:
            raise ValueError(f"{path}: artwork lacks extractable label text and fonts")
        for xref, ext, kind, name, *_ in fonts:
            if kind == "Type3" or ext not in ("ttf", "pfa", "pfb") or not doc.extract_font(xref)[3]:
                raise ValueError(f"{path}: unexpected, unembedded or Type 3 font: {name} ({kind}, {ext})")
        smallest = min(sizes)
        if smallest + 0.01 < min_bp:
            raise ValueError(f"{path}: minimum placed label {smallest:.2f} bp, below {min_bp:.2f} bp")
        return smallest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path, nargs="+")
    p.add_argument("--placed-width-bp", type=float, default=396)
    p.add_argument("--min-bp", type=float, default=8)
    args = p.parse_args()
    if args.placed_width_bp <= 0 or args.min_bp <= 0:
        p.error("positive placement width and minimum type size required")
    for path in args.pdf:
        size = check_artwork(path, args.placed_width_bp, args.min_bp)
        print(f"{path}: minimum placed label {size:.2f} bp at {args.placed_width_bp:g} bp wide")


if __name__ == "__main__":
    main()
