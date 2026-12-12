"""Measure text sizes for a vector figure at its actual inclusion width.

The width argument is in TeX points (72.27 pt per inch). PDF font sizes and
page coordinates are in big points (72 bp per inch). This check complements
visual inspection of the system-built manuscript; it does not build it.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import pymupdf


TEX_PT_PER_BP = 72.27 / 72


@dataclass(frozen=True)
class Audit:
    source_width_bp: float
    placed_width_tex_pt: float
    smallest_placed_tex_pt: float
    text_spans: int


def check(
    path: Path, *, placed_width_tex_pt: float, min_tex_pt: float, tolerance_tex_pt: float = 0.01,
) -> Audit:
    if placed_width_tex_pt <= 0 or min_tex_pt <= 0 or tolerance_tex_pt < 0:
        raise ValueError("Expected a positive placement width and type size, and nonnegative tolerance")
    with pymupdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError(f"Verify each figure asset separately: {path} contains {len(doc)} pages")
        page = doc[0]
        width = page.rect.width
        # Extract vector text, not pixel-based estimates. Material outside the
        # media box is an error independent of the type-size requirement.
        clipped: list[str] = []
        spans: list[tuple[float, str]] = []
        for block in page.get_text("dict", clip=pymupdf.INFINITE_RECT())["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    if not span["text"].strip():
                        continue
                    bbox = pymupdf.Rect(span["bbox"])
                    if not (page.rect + (-0.2, -0.2, 0.2, 0.2)).contains(bbox):
                        clipped.append(span["text"])
                    size_tex_pt = span["size"] * placed_width_tex_pt / width
                    spans.append((size_tex_pt, span["text"]))
        if clipped:
            raise ValueError(f"{path}: vector text extends outside the page: {clipped!r}")
        if not spans:
            raise ValueError(f"{path}: no checkable vector text")
        smallest, text = min(spans)
        if smallest + tolerance_tex_pt < min_tex_pt:
            raise ValueError(
                f"{path}: {text!r} is {smallest:.3f} TeX pt at the placed width; require {min_tex_pt:.3f} pt"
            )
        return Audit(width, placed_width_tex_pt, smallest, len(spans))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--placed-width-tex-pt", type=float, required=True)
    parser.add_argument("--min-tex-pt", type=float, required=True)
    args = parser.parse_args()
    result = check(args.pdf, placed_width_tex_pt=args.placed_width_tex_pt, min_tex_pt=args.min_tex_pt)
    print(f"{args.pdf}: {result.source_width_bp:.3f} bp authored, {result.placed_width_tex_pt:.3f} TeX pt placed; "
          f"minimum of {result.text_spans} spans is {result.smallest_placed_tex_pt:.3f} TeX pt")


if __name__ == "__main__":
    main()
