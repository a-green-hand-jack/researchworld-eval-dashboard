"""Inspect issued PDFs without building LaTeX. Coordinates are PDF points.

For an integrated build, pass its sibling built-from and the full expected
source commit. A regions JSON array can target specific displayed areas:
  [{"label": "Figure 1 axes", "page": 4, "bbox": [48, 90, 545, 278],
    "min_pt": 8, "require": ["Reference coverage"]}]
Page numbers are 1-based; bbox is left, top, right, bottom, with top-left origin.
Optional --crops DIR writes those exact regions as PNGs for human inspection.
For a stand-alone asset, use --min-font and optionally --placed-width-pt;
without a width, the check is at the asset's native size.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pymupdf as fitz


def verify_build(built_from, expected):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", expected):
        raise ValueError("supply a full expected source commit SHA")
    actual = built_from.read_text(encoding="utf-8").strip()
    if actual != expected:
        raise ValueError(f"stale/wrong build: expected {expected}, built from {actual}")


def iter_spans(page):
    for block in page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)["blocks"]:
        for line in block.get("lines", ()):
            for span in line["spans"]:
                if span["text"].strip():
                    yield span


def check_region(page, label, bbox, minimum, required=(), scale=1.0):
    """Return findings for text centered in bbox, including boundary intersections."""
    if page.rotation:
        raise ValueError(f"{label}: rotated PDF pages are unsupported")
    box = fitz.Rect(bbox)
    if box.is_empty or not page.rect.contains(box):
        raise ValueError(f"{label}: region {box} is empty or outside its page {page.rect}")
    spans = []
    errors = []
    for span in iter_spans(page):
        sb = fitz.Rect(span["bbox"])
        center = (sb.tl + sb.br) * 0.5
        if not box.contains(center):
            continue
        spans.append(span)
        size = span["size"] * scale
        if size + 0.025 < minimum:
            errors.append(f"{label}: {size:.2f} pt < {minimum:.2f} pt: {span['text']!r}")
        if not (box + (-0.75, -0.75, 0.75, 0.75)).contains(sb):
            errors.append(f"{label}: text crosses inspected boundary: {span['text']!r}")
    if not spans:
        errors.append(f"{label}: no extractable vector text in region")
    text = " ".join(" ".join(s["text"] for s in spans).split())
    for snippet in required:
        if snippet not in text:
            errors.append(f"{label}: required text not found: {snippet!r}")
    stats = {"label": label, "spans": len(spans),
             "sizes_pt": sorted({round(s["size"] * scale, 2) for s in spans})}
    return stats, errors


def check_links(doc):
    links, errors = [], []
    for i, page in enumerate(doc, start=1):
        decoded = {link["xref"]: link for link in page.get_links()}
        for xref, annot_type, _ in page.annot_xrefs():
            if annot_type != fitz.PDF_ANNOT_LINK:
                continue
            link = decoded.get(xref, {})
            # The high-level API can e.g. decode /Launch as remote-goto.
            # Inspect the real annotation action, not that classification.
            raw = doc.xref_get_key(xref, "A/S")[1]
            if raw == "null" and doc.xref_get_key(xref, "Dest")[0] != "null":
                raw = "/GoTo"
            kind = {"/GoTo": "goto", "/URI": "uri", "/Launch": "launch",
                    "/GoToR": "remote-goto", "/Named": "named"}.get(raw, raw)
            record = {"page": i, "xref": xref, "kind": kind}
            for key in ("uri", "file", "name"):
                if key in link:
                    record[key] = link[key]
            if kind == "goto":
                ix = link.get("page", -1)
                record["destination_page"] = ix + 1
                if not 0 <= ix < len(doc):
                    errors.append(f"page {i}: unresolved internal link: {record!r}")
            elif kind == "uri":
                if not link.get("uri", "").lower().startswith(("https://", "http://", "mailto:")):
                    errors.append(f"page {i}: inspect unexpected URI action: {record!r}")
            else:
                errors.append(f"page {i}: inspect unexpected {kind} link action: {record!r}")
            if doc.xref_get_key(xref, "A/Next")[0] != "null":
                errors.append(f"page {i}: inspect chained link actions: {record!r}")
            links.append(record)
    return links, errors


def check_type1_fonts(pdf):
    """Inspect embedded font programs, including inside figure Form XObjects."""
    out = subprocess.run(["pdffonts", str(pdf.resolve())], capture_output=True,
                         check=True, text=True).stdout
    fonts, errors = [], []
    for row in out.splitlines()[2:]:
        try:
            name, rest = row.split(maxsplit=1)
            kind, encoding, embedded, subset, unicode, xref, generation = rest.rsplit(maxsplit=6)
        except ValueError as exc:
            raise ValueError(f"unreadable pdffonts output: {row!r}") from exc
        fonts.append({"name": name, "type": kind, "embedded": embedded,
                      "encoding": encoding, "subset": subset, "unicode": unicode,
                      "xref": f"{xref} {generation}"})
        if kind not in {"Type 1", "Type 1C", "CID Type 0C"} or embedded != "yes":
            errors.append(f"{name}: expected embedded Type 1, found {kind} (embedded={embedded})")
    if not fonts:
        errors.append("no fonts found in PDF")
    return fonts, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--built-from", type=Path)
    parser.add_argument("--expect-commit")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--regions", type=Path)
    scope.add_argument("--min-font", type=float)
    parser.add_argument("--placed-width-pt", type=float)
    parser.add_argument("--crops", type=Path)
    parser.add_argument("--type1", action="store_true", help="require embedded Type 1/CFF fonts")
    args = parser.parse_args(argv)
    if bool(args.built_from) != bool(args.expect_commit):
        parser.error("--built-from and --expect-commit must be supplied together")
    if args.regions and not args.built_from:
        parser.error("an integrated regions check requires --built-from and --expect-commit")
    if args.min_font is not None and not 0 < args.min_font < float("inf"):
        parser.error("--min-font must be positive and finite")
    if args.placed_width_pt is not None:
        if args.min_font is None or not 0 < args.placed_width_pt < float("inf"):
            parser.error("--placed-width-pt needs --min-font and a positive finite width")
    if args.built_from:
        verify_build(args.built_from, args.expect_commit)
    with fitz.open(args.pdf) as doc:
        if not doc.is_pdf or not len(doc):
            raise ValueError("an inspectable PDF with at least one page is required")
        if args.regions:
            regions = json.loads(args.regions.read_text(encoding="utf-8"))
            if not isinstance(regions, list) or not regions:
                raise ValueError("regions must be a nonempty JSON array")
        elif args.min_font:
            regions = [{"label": f"page-{i}", "page": i, "bbox": list(page.rect),
                        "min_pt": args.min_font} for i, page in enumerate(doc, start=1)]
        else:
            regions = []
        stats, errors = [], []
        for i, region in enumerate(regions, start=1):
            label = str(region["label"])
            index = region["page"] - 1
            if not 0 <= index < len(doc) or not 0 < region["min_pt"] < float("inf"):
                raise ValueError(f"{label}: invalid page or minimum font size")
            page = doc[index]
            scale = args.placed_width_pt / page.rect.width if args.placed_width_pt else 1.0
            got, failures = check_region(page, label, region["bbox"], region["min_pt"],
                                         region.get("require", []), scale)
            stats.append(got)
            errors.extend(failures)
            if args.crops:
                args.crops.mkdir(parents=True, exist_ok=True)
                name = re.sub(r"[^a-zA-Z0-9_-]+", "-", label).strip("-")
                page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=fitz.Rect(region["bbox"])).save(
                    args.crops / f"{i:02d}-{name}.png")
        links, link_errors = check_links(doc)
        errors.extend(link_errors)
        fonts = None
        if args.type1:
            fonts, font_errors = check_type1_fonts(args.pdf)
            errors.extend(font_errors)
        print(json.dumps({"pages": len(doc), "regions": stats, "links": links, "fonts": fonts,
                          "findings": errors}, ensure_ascii=False, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(str(error))
