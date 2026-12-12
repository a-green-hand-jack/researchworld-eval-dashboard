"""Preflight vector-display text at its actual placement scale; no TeX build.

Example: python -m presentation.check_pdf c1.pdf --min-tex-pt 8 \
    --manuscript system-document.pdf --anchor 'Wrong among agreements'

With no manuscript yet, specify --width-in for the expected placement width.
This checks text size, searchable text and outer crop only, not overlap, legends,
internal clipping or print quality. Inspect the built pages as well.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import pymupdf

BP_PER_IN = 72.0
TEX_PT_PER_IN = 72.27


@dataclass(frozen=True)
class Span:
    text: str
    bp: float
    bbox: pymupdf.Rect
    page: int


@dataclass(frozen=True)
class Check:
    placement_width_in: float
    min_tex_pt: float
    smallest_text: str
    manuscript_pages: tuple[int, ...]


def _spans(page: pymupdf.Page) -> list[Span]:
    data = page.get_text("dict", clip=pymupdf.INFINITE_RECT())
    return [
        Span(span["text"].strip(), span["size"], pymupdf.Rect(span["bbox"]), page.number + 1)
        for block in data["blocks"] if "lines" in block
        for line in block["lines"]
        for span in line["spans"] if span["text"].strip()
    ]


def _matching_anchor(spans: list[Span], anchor: str, name: str) -> Span:
    # A uniquely matching full span prevents an in-prose mention of a chart
    # label from silently substituting for the embedded text.
    hits = [span for span in spans if span.text == anchor]
    if len(hits) != 1:
        raise ValueError(f"expected exactly one full span {anchor!r} in {name}; found {len(hits)}")
    return hits[0]


def check_pdf(
    asset_path: Path,
    *,
    min_tex_pt: float,
    width_in: float | None = None,
    manuscript_path: Path | None = None,
    anchors: tuple[str, ...] = (),
) -> Check:
    if not min_tex_pt > 0:
        raise ValueError("font floor must be positive")
    with pymupdf.open(asset_path) as source:
        if len(source) != 1:
            raise ValueError(f"{asset_path} must be a one-page figure PDF")
        page = source[0]
        if page.rotation != 0:
            raise ValueError(f"{asset_path} is rotated; check text and placement manually")
        source_spans = _spans(page)
        if not source_spans:
            raise ValueError(f"{asset_path} has no extractable text; check font embedding/export")
        crop_with_tolerance = page.rect + (-0.25, -0.25, 0.25, 0.25)
        outside = [span.text for span in source_spans if not crop_with_tolerance.contains(span.bbox)]
        if outside:
            raise ValueError(f"{asset_path} has text outside the figure crop: {outside!r}")
        native_width = page.rect.width

    placed_pages: tuple[int, ...] = ()
    if manuscript_path is not None:
        if len(set(anchors)) != len(anchors) or len(anchors) == 0:
            raise ValueError("use one or more distinct --anchor strings with --manuscript")
        with pymupdf.open(manuscript_path) as document:
            placed_spans = [span for page in document for span in _spans(page)]
        src = [_matching_anchor(source_spans, a, str(asset_path)) for a in anchors]
        dst = [_matching_anchor(placed_spans, a, str(manuscript_path)) for a in anchors]
        placed_pages = tuple(sorted({d.page for d in dst}))
        if len(placed_pages) != 1:
            raise ValueError(f"anchors from {asset_path} land on different manuscript pages: {placed_pages}")
        scales = [d.bp / s.bp for s, d in zip(src, dst, strict=True)]
        if max(scales) - min(scales) > 0.001:
            raise ValueError(f"inconsistent font scaling from figure anchors: {scales!r}")
        scale = min(scales)
        measured_width_in = native_width * scale / BP_PER_IN
        if width_in is not None and abs(measured_width_in - width_in) > 0.01:
            raise ValueError(f"measured width {measured_width_in:.3f} in differs from expected {width_in:g} in")
    else:
        if anchors or width_in is None or not width_in > 0:
            raise ValueError("use a positive --width-in alone, or --manuscript with --anchor")
        measured_width_in = width_in
        scale = BP_PER_IN * width_in / native_width

    smallest = min(source_spans, key=lambda s: s.bp)
    scaled_tex_pt = smallest.bp * scale * TEX_PT_PER_IN / BP_PER_IN
    if scaled_tex_pt + 0.005 < min_tex_pt:
        raise ValueError(
            f"{asset_path}: {smallest.text!r} is only {scaled_tex_pt:.2f} TeX pt "
            f"at {measured_width_in:.3f} in (<{min_tex_pt:g} TeX pt)"
        )
    return Check(measured_width_in, scaled_tex_pt, smallest.text, placed_pages)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("--min-tex-pt", required=True, type=float)
    parser.add_argument("--width-in", type=float)
    parser.add_argument("--manuscript", type=Path)
    parser.add_argument("--anchor", action="append", default=[])
    args = parser.parse_args()
    try:
        result = check_pdf(
            args.asset,
            min_tex_pt=args.min_tex_pt,
            width_in=args.width_in,
            manuscript_path=args.manuscript,
            anchors=tuple(args.anchor),
        )
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(
        f"{args.asset}: minimum {result.min_tex_pt:.2f} TeX pt at "
        f"{result.placement_width_in:.3f} in ({result.smallest_text!r})"
        + (f", manuscript p. {result.manuscript_pages[0]}" if result.manuscript_pages else "")
    )


if __name__ == "__main__":
    main()
