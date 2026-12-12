#!/usr/bin/env python3
"""Measure text as placed in the system PDF, not in its standalone assets.

Inventory is the proof skill's JSON with an added top-level `type_regions`
object keyed by each exhibit label. Each value is a nonempty list like
[{"name": "artwork", "bbox": [72, 98, 468, 274], "floor_bp": 9.0}].
Bounds use PyMuPDF's top-left, unrotated physical-page coordinates. Read them
on the exact system PDF and include a region for captions if checking them.
This checks extractable text only; paths/raster labels, contrast, and cropped
geometry still require human inspection. Never treat an empty region as pass.
"""

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import pymupdf as fitz


TOLERANCE_BP = 0.05  # PDF quantization; record the exact smallest reported size


def audit(pdf, inventory, expected_revision, built_from):
    if not re.fullmatch(r"[a-f0-9]{40,64}", expected_revision):
        raise ValueError("--revision must be the full source commit")
    if expected_revision != built_from.read_text(encoding="utf-8").strip():
        raise ValueError("built-from disagrees with --revision")
    if expected_revision != inventory["revision"]:
        raise ValueError("proof inventory disagrees with --revision")
    exhibits = {entry["label"]: entry for entry in inventory["exhibits"]}
    if not exhibits or len(exhibits) != len(inventory["exhibits"]):
        raise ValueError("expected at least one exhibit and unique exhibit labels")
    regions = inventory["type_regions"]
    if set(exhibits) != set(regions):
        raise ValueError("type_regions must cover exactly the inventoried exhibits")

    blob = pdf.read_bytes()
    receipt = {
        "revision": expected_revision,
        "pdf_sha256": hashlib.sha256(blob).hexdigest(),
        "scope": "extractable text spans only, not a placed proof sign-off",
        "tolerance_bp": TOLERANCE_BP,
        "regions": [],
    }
    n_findings = 0
    with fitz.open(stream=blob, filetype="pdf") as doc:
        if len(doc) != inventory["page_count"]:
            raise ValueError("actual page count disagrees with proof inventory")
        pages = {}
        for label, exhibit in exhibits.items():
            page_index = exhibit["page"] - 1
            if not 0 <= page_index < len(doc) or not regions[label]:
                raise ValueError(f"{label}: missing regions or invalid physical page")
            if page_index not in pages:
                page = doc[page_index]
                bounds = page.rect * page.derotation_matrix
                spans = [
                    span
                    for block in page.get_text("dict")["blocks"]
                    if block["type"] == 0
                    for line in block["lines"]
                    for span in line["spans"]
                    if span["text"].strip()
                ]
                pages[page_index] = (bounds, spans)
            bounds, spans = pages[page_index]
            names = set()
            for region in regions[label]:
                name = region["name"]
                coords = region["bbox"]
                floor = region["floor_bp"]
                if not name or name in names:
                    raise ValueError(f"{label}: missing or duplicate region name")
                names.add(name)
                if len(coords) != 4 or not all(map(math.isfinite, coords)):
                    raise ValueError(f"{label}/{name}: invalid bbox")
                box = fitz.Rect(coords)
                if box.is_empty or box not in bounds or not math.isfinite(floor) or floor <= 0:
                    raise ValueError(f"{label}/{name}: bbox outside page or invalid type floor")
                marked = [s for s in spans if box.intersects(fitz.Rect(s["bbox"]))]
                small = [s for s in marked if s["size"] + TOLERANCE_BP < floor]
                crossing = [s for s in marked if fitz.Rect(s["bbox"]) not in box]
                flags = []
                if not marked:
                    flags.append("no extractable text: check bounds and inspect outlines/raster manually")
                if small:
                    flags.append("span below floor")
                if crossing:
                    flags.append("span crosses region boundary: inspect bounds and possible clipping")
                n_findings += len(flags)
                receipt["regions"].append({
                    "label": label,
                    "page": page_index + 1,
                    "name": name,
                    "bbox": coords,
                    "floor_bp": floor,
                    "span_count": len(marked),
                    "min_bp": min((s["size"] for s in marked), default=None),
                    "flags": flags,
                    "below_floor": [_record(s) for s in small],
                    "crosses_boundary": [_record(s) for s in crossing],
                })
    return receipt, n_findings


def _record(span):
    return {key: span[key] for key in ("text", "size", "font", "bbox")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="actual system-built document.pdf")
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--built-from", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    try:
        receipt, findings = audit(
            args.pdf, json.loads(args.inventory.read_text(encoding="utf-8")),
            args.revision, args.built_from,
        )
    except (KeyError, OSError, ValueError, TypeError, RuntimeError) as error:
        print(f"proof type audit: {error}", file=sys.stderr)
        return 2
    print(json.dumps(receipt, indent=2, ensure_ascii=False))
    return int(findings != 0)


if __name__ == "__main__":
    raise SystemExit(main())
