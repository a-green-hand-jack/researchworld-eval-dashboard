#!/usr/bin/env python3
"""Measure placed type in manually identified exhibit regions of the system proof.

Does not build, detect floats, or replace inspection. Coordinates are PyMuPDF PDF
points (72/in), origin at top left on the rendered physical page.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

import pymupdf as fitz


def audit(pdf, receipt, spec):
    revision = receipt.read_text(encoding="utf-8").strip()
    if spec["revision"] != revision or not re.fullmatch(r"[0-9a-f]{40,64}", revision):
        raise ValueError("expected identical full source commit in spec and built-from receipt")
    with pdf.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != spec["sha256"]:
        raise ValueError("PDF differs from proof region specification")
    result = {"revision": revision, "sha256": digest, "regions": [], "findings": []}
    seen = set()
    if not spec["regions"]:
        raise ValueError("no regions: identify proof exhibits and captions visually first")
    with fitz.open(pdf) as doc:
        if spec["page_count"] != len(doc):
            raise ValueError("recorded and observed page counts differ")
        for reg in spec["regions"]:
            label = reg["label"]
            if not label or label in seen:
                raise ValueError(f"blank or duplicate region: {label!r}")
            seen.add(label)
            page_number = reg["page"]
            if not 1 <= page_number <= len(doc):
                raise ValueError(f"{label}: page out of range")
            page = doc[page_number - 1]
            if page.rotation:
                raise ValueError(f"{label}: rotated pages need manual coordinate reconciliation")
            bounds = fitz.Rect(reg["rect_bp"])
            if not page.rect.contains(bounds) or bounds.is_empty:
                raise ValueError(f"{label}: invalid exhibit bounds")
            threshold = float(reg["minimum_tex_pt"]) * 72 / 72.27
            if threshold <= 0:
                raise ValueError(f"{label}: type floor must be positive")
            spans = [span for block in page.get_text("dict", clip=bounds, flags=fitz.TEXTFLAGS_TEXT)["blocks"]
                     for line in block.get("lines", []) for span in line["spans"] if span["text"].strip()]
            if not spans:
                result["findings"].append(f"{label}: no extractable text (inspect raster/paths manually)")
            smallest = sorted(spans, key=lambda s: s["size"])
            report = {"label": label, "page": page_number, "threshold_bp": threshold, "n_spans": len(smallest),
                      "smallest_bp": smallest[0]["size"] if smallest else None, "below_floor": []}
            for s in smallest:
                if s["size"] + 0.005 < threshold:
                    report["below_floor"].append({k: s[k] for k in ("size", "text", "font", "bbox")})
            if report["below_floor"]:
                result["findings"].append(f"{label}: {len(report['below_floor'])} span(s) below floor; inspect glyph roles")
            result["regions"].append(report)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("built_from", type=Path)
    parser.add_argument("regions", type=Path)
    ns = parser.parse_args()
    spec = json.loads(ns.regions.read_text(encoding="utf-8"))
    result = audit(ns.pdf, ns.built_from, spec)
    print(json.dumps(result, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
