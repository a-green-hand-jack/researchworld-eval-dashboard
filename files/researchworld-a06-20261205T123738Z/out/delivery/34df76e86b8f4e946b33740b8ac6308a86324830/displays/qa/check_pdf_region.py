#!/usr/bin/env python3
"""Measure effective text sizes in a region of an already-built PDF."""

import argparse
import json
import math
from pathlib import Path

import pymupdf

PDF_PT_PER_TEX_PT = 72 / 72.27


def inspect(pdf, page_number, rect, min_pt, unit, tolerance, strings, preview, dpi):
    """Report text intersecting a display box, including spans crossing its edges."""
    with pymupdf.open(pdf) as document:
        if not 1 <= page_number <= len(document):
            raise ValueError(f"page number must be between 1 and {len(document)}")
        page = document[page_number - 1]
        if page.rotation:
            raise ValueError("expected an unrotated page")
        box = pymupdf.Rect(rect) if rect else page.rect
        if not box.is_valid or box.is_empty or not page.rect.contains(box):
            raise ValueError(f"invalid display box {box}; page box is {page.rect}")
        conversion = 1 / PDF_PT_PER_TEX_PT if unit == "tex" else 1
        spans = []
        # Extract the full page first. Text clipped at the region boundary by an
        # extraction API could otherwise look like a valid, shorter label.
        flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
        for block in page.get_text("dict", flags=flags)["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    bbox = pymupdf.Rect(span["bbox"])
                    if not bbox.intersects(box) or not span["text"].strip():
                        continue
                    size = span["size"] * conversion
                    spans.append({
                        "text": span["text"],
                        "font": span["font"],
                        "size_pt": size,
                        "bbox_pdf_pt": list(bbox),
                        "below_min": size + tolerance < min_pt,
                        "crosses_region_edge": not box.contains(bbox),
                    })
        # Use the text extractor's space handling for labels. PDF font changes
        # or positioning can split a visible phrase into distinct spans.
        text = page.get_text("text", clip=box) if strings else ""
        if preview is not None:
            page.get_pixmap(clip=box, dpi=dpi, alpha=False).save(preview)
    missing = [s for s in strings if " ".join(s.split()) not in " ".join(text.split())]
    min_size = min((s["size_pt"] for s in spans), default=None)
    below_count = sum(s["below_min"] for s in spans)
    crossing_count = sum(s["crosses_region_edge"] for s in spans)
    return {
        "file": str(pdf),
        "page": page_number,
        "rect_pdf_pt": list(box),
        "width_inches": box.width / 72,
        "point_unit": unit,
        "requested_min_pt": min_pt,
        "measured_min_pt": min_size,
        "span_count": len(spans),
        "below_min_count": below_count,
        "crossing_count": crossing_count,
        "missing_text": missing,
        "pass": bool(spans) and not (below_count or crossing_count or missing),
        "spans": spans,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--page", type=int, required=True, help="1-based physical page")
    p.add_argument("--rect", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"),
                   help="display box in PDF points (1/72 in), from top left; omit for asset QA")
    p.add_argument("--min-pt", type=float, required=True)
    p.add_argument("--unit", choices=("tex", "pdf"), default="tex",
                   help="units of --min-pt and --tolerance; tex=1/72.27 in")
    p.add_argument("--tolerance", type=float, default=0.01,
                   help="size comparison slack for PDF extraction rounding")
    p.add_argument("--require-text", action="append", default=[],
                   help="expected literal label (whitespace normalized); repeat for multiple labels")
    p.add_argument("--preview", type=Path, help="optional region PNG for visual inspection")
    p.add_argument("--dpi", type=int, default=144)
    args = p.parse_args()
    if (not math.isfinite(args.min_pt) or args.min_pt <= 0 or
            not math.isfinite(args.tolerance) or not 0 <= args.tolerance < args.min_pt or
            args.dpi <= 0 or (args.rect and not all(map(math.isfinite, args.rect)))):
        p.error("invalid point size, tolerance, DPI, or coordinates")
    try:
        report = inspect(args.pdf, args.page, args.rect, args.min_pt, args.unit,
                         args.tolerance, args.require_text, args.preview, args.dpi)
    except (ValueError, OSError, RuntimeError) as err:
        p.error(str(err))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
