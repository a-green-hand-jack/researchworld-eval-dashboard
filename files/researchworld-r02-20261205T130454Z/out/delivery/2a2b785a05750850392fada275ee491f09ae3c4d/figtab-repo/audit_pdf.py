#!/usr/bin/env python3
"""Inspect searchable display text in a standalone or system-built PDF.

Use a page-space rectangle around a placed display (excluding its caption if
caption and body have different requirements). A coordinate rectangle is only
an extraction filter; inspect the rendered page separately for collisions,
clipped graphics, contrast and float placement.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys

import pymupdf


TEX_PT_PER_PDF_POINT = 72.27 / 72


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be finite and positive")
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="1-indexed PDF page")
    parser.add_argument(
        "--box", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"),
        help="restrict to a placed display; top-left origin, PDF points",
    )
    parser.add_argument(
        "--width-pt", type=positive,
        help="planned placement width in TeX pt; only for a standalone figure PDF",
    )
    parser.add_argument("--min-pt", type=positive, required=True, help="minimum TeX pt")
    parser.add_argument("--require-text", action="append", default=[], help="expected literal text")
    args = parser.parse_args()
    if args.box is not None and args.width_pt is not None:
        parser.error("--box audits an actual placement; omit --width-pt")
    with pymupdf.open(args.pdf) as doc:
        if not 1 <= args.page <= len(doc):
            parser.error(f"page must be between 1 and {len(doc)}")
        page = doc[args.page - 1]
        if page.rotation:
            parser.error("expected an unrotated page")
        selection = pymupdf.Rect(args.box) if args.box is not None else None
        if selection is not None and (
            not all(math.isfinite(v) for v in args.box)
            or selection.is_empty or not page.rect.contains(selection)
        ):
            parser.error("--box must be a nonempty rectangle inside the page")
        # An explicit infinite clip allows spotting text extending beyond the page.
        # Omit image data: only searchable text can satisfy these checks.
        blocks = page.get_text(
            "dict", clip=pymupdf.INFINITE_RECT(), flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES,
            sort=True,
        )["blocks"]
        point_factor = TEX_PT_PER_PDF_POINT
        if args.width_pt is not None:
            point_factor = args.width_pt / page.rect.width
        sizes: list[float] = []
        lines: list[str] = []
        issues: list[str] = []
        page_slop = page.rect + (-0.5, -0.5, 0.5, 0.5)
        for block in blocks:
            for line in block.get("lines", []):
                parts: list[str] = []
                for span in line["spans"]:
                    text = span["text"]
                    rect = pymupdf.Rect(span["bbox"])
                    center = (rect.tl + rect.br) / 2
                    if not text.strip() or (selection is not None and not selection.contains(center)):
                        continue
                    parts.append(text)
                    size = point_factor * span["size"]
                    sizes.append(size)
                    # A small tolerance is for PDF font-size rounding only.
                    if size < args.min_pt - 0.01:
                        issues.append(f"{size:.3f} pt < {args.min_pt:g} pt: {text!r} at {tuple(rect)}")
                    if not page_slop.contains(rect):
                        issues.append(f"text box outside page: {text!r} at {tuple(rect)}")
                if parts:
                    lines.append("".join(parts))
        extracted = normalized(" ".join(lines))
        for literal in args.require_text:
            if normalized(literal) not in extracted:
                issues.append(f"required text not extracted: {literal!r}")
        if not sizes:
            issues.append("no searchable text in display region")
        scope = f"{args.pdf}, page {args.page}"
        if sizes:
            print(f"{scope}: {len(sizes)} text spans, {min(sizes):.3f}–{max(sizes):.3f} TeX pt")
        for message in issues:
            print(f"{scope}: {message}", file=sys.stderr)
        return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
