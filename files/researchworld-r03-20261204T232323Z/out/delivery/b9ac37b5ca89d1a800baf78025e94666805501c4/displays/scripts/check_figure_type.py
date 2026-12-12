#!/usr/bin/env python3
"""Audit searchable text sizes in a vector plot or a box of the system-built paper."""

import argparse
import math
from pathlib import Path
import sys

import pymupdf


BP_PER_TEX_PT = 72 / 72.27


def positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite number")
    return number


def audit(
    pdf: Path,
    page_number: int,
    minimum_tex_pt: float,
    placed_width_bp: float | None,
    box: list[float] | None,
    required: list[str],
) -> tuple[list[str], list[str]]:
    """Return audit messages and violations; coordinates/sizes in PDF big points."""
    with pymupdf.open(pdf) as document:
        if not 1 <= page_number <= len(document):
            raise ValueError(f"page {page_number} is outside 1..{len(document)}")
        page = document[page_number - 1]
        # get_text uses unrotated coordinates. Refuse a rotated page rather than
        # silently comparing boxes in different coordinate systems.
        if page.rotation:
            raise ValueError("page must be unrotated")
        clip = pymupdf.Rect(box) if box else page.rect
        if not all(math.isfinite(v) for v in clip) or not clip.is_valid or clip.is_empty or clip not in page.rect:
            raise ValueError(f"box must be finite and nonempty within page {page.rect}")
        flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
        blocks = page.get_text("dict", clip=clip, flags=flags)["blocks"]
        lines = [line for block in blocks if block["type"] == 0 for line in block["lines"]]
        spans = [(span["text"].strip(), span["size"]) for line in lines for span in line["spans"]]
        spans = [(text, size) for text, size in spans if text]
        extracted = " ".join(" ".join(s["text"] for s in line["spans"]) for line in lines)
        scale = placed_width_bp / page.rect.width if placed_width_bp is not None else 1.0

    messages = [f"{pdf}, page {page_number}: {len(spans)} searchable text spans; scale {scale:.5f}"]
    if spans:
        smallest = min(size for _, size in spans) * scale / BP_PER_TEX_PT
        messages.append(f"Smallest extracted span: {smallest:.3f} TeX pt")
    violations = [] if spans else ["No searchable text spans inside region."]
    for label in required:
        if " ".join(label.split()) not in " ".join(extracted.split()):
            violations.append(f"Missing expected label: {label!r}")
    for text, size in spans:
        size_tex_pt = size * scale / BP_PER_TEX_PT
        # Account only for PDF text matrix / extraction floating-point error.
        if size_tex_pt + 0.001 < minimum_tex_pt:
            violations.append(f"{text!r}: {size_tex_pt:.3f} TeX pt < {minimum_tex_pt:g} TeX pt")
    return messages, violations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1, help="one-indexed PDF page (default: 1)")
    parser.add_argument("--minimum-tex-pt", required=True, type=positive)
    placement = parser.add_mutually_exclusive_group()
    placement.add_argument(
        "--placed-width-bp", type=positive, help="preflight: proposed placed width of the full plot PDF"
    )
    placement.add_argument(
        "--box", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
        help="paper audit: bound the plotted text on an unrotated PDF page (origin top-left, in bp)",
    )
    parser.add_argument("--require", action="append", default=[], metavar="LABEL", help="expected searchable text")
    args = parser.parse_args()
    try:
        messages, violations = audit(
            args.pdf, args.page, args.minimum_tex_pt, args.placed_width_bp, args.box, args.require,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    for message in messages:
        print(message)
    for violation in violations:
        print(violation, file=sys.stderr)
    return int(bool(violations))


if __name__ == "__main__":
    sys.exit(main())
