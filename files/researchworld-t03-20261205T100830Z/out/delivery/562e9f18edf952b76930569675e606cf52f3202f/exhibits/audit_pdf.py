"""Check exhibit inventory, placed type and links in a system-built paper PDF.

This tool does not build TeX or replace a visual inspect of the exact release build.
Coordinates for --region are PDF points in PyMuPDF's top-left convention.
"""

import argparse
from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlparse

import pymupdf


def link_inventory(doc):
    counts = Counter()
    problems = []
    for ix, page in enumerate(doc, 1):
        links = {x["xref"]: x for x in page.get_links()}
        # Iterate raw link annotations too; parsers may omit unsupported actions.
        for xref, kind, _ in page.annot_xrefs():
            if kind != pymupdf.PDF_ANNOT_LINK:
                continue
            link = links.get(xref, {})
            action_type, action = doc.xref_get_key(xref, "A/S")
            if action_type == "null" and doc.xref_get_key(xref, "Dest")[0] != "null":
                action = "/GoTo"
            counts[action] += 1
            if action == "/GoTo":
                target = link.get("page", -1)
                if not (isinstance(target, int) and 0 <= target < len(doc)):
                    problems.append(f"page {ix}, link {xref}: unresolved internal destination")
            elif action == "/URI":
                uri = link.get("uri", "")
                target = urlparse(uri)
                if not ((target.scheme in {"http", "https"} and bool(target.netloc))
                        or (target.scheme == "mailto" and bool(target.path))):
                    problems.append(f"page {ix}, link {xref}: non-web or malformed URI {uri!r}")
            else:
                problems.append(f"page {ix}, link {xref}: unexpected action {action}")
            if any(doc.xref_get_key(xref, k)[0] != "null" for k in ("A/Next", "AA")):
                problems.append(f"page {ix}, link {xref}: contains an additional action")
    return counts, problems


def parse_region(spec):
    try:
        name, page, bbox = spec.split(":", maxsplit=2)
        box = pymupdf.Rect([float(x) for x in bbox.split(",")])
        number = int(page)
        if number <= 0 or box.is_empty or box.is_infinite or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError
    except (ValueError, TypeError):
        raise argparse.ArgumentTypeError("expected label:page:x0,y0,x1,y1 (1-based page, positive-area box)") from None
    return name, number, box


def page_spans(page):
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                if span["text"].strip():
                    yield span


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--built-from", type=Path, required=True, help="matching system document branch sidecar")
    parser.add_argument("--commit", required=True, help="full SHA of intended source commit")
    parser.add_argument("--caption", action="append", default=[], help="exact caption prefix, e.g. 'Figure 1:'")
    parser.add_argument("--region", type=parse_region, action="append", default=[],
                        help="label:page:x0,y0,x1,y1 (table/plot including labels)")
    parser.add_argument("--min-type", type=float, default=8, help="ordinary region labels in PDF points; default 8")
    parser.add_argument("--crop-dir", type=Path, help="optional grayscale PNG output outside delivery tree")
    args = parser.parse_args()
    revision = args.built_from.read_text().strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or revision != args.commit:
        parser.exit(1, f"Built from {revision!r}, not {args.commit!r}; cannot audit a stale build.\n")
    print(f"Exact source commit: {revision}")
    with pymupdf.open(args.pdf) as doc:
        pages = [p.get_text(sort=True) for p in doc]
        print(f"Pages: {len(pages)}")
        counts, errors = link_inventory(doc)
        print(f"Link actions: {dict(sorted(counts.items()))}")
        for caption in args.caption:
            pattern = re.compile(r"^\s*" + re.escape(caption) + r"\s*", re.M)
            matches = [i + 1 for i, p in enumerate(pages) for _ in pattern.finditer(p)]
            if len(matches) != 1:
                errors.append(f"{caption!r}: expected one rendered caption, got pages {matches}")
            else:
                print(f"{caption} page {matches[0]}")
        for name, ix, region in args.region:
            if ix > len(doc) or not doc[ix - 1].rect.contains(region):
                errors.append(f"{name}: box outside page {ix}")
                continue
            page = doc[ix - 1]
            spans = [s for s in page_spans(page) if pymupdf.Rect(s["bbox"]).intersects(region)]
            if not spans:
                errors.append(f"{name}: no searchable font labels at page {ix} in {region}")
                continue
            minimum = min(s["size"] for s in spans)
            print(f"{name}: page {ix}, {len(spans)} searchable spans, min {minimum:.2f} PDF pt")
            for s in spans:
                if s["size"] < args.min_type - 0.05:
                    errors.append(f"{name}: {s['size']:.2f} pt — {s['text']!r}; verify if math script or undersized label")
                if not region.contains(pymupdf.Rect(s["bbox"])):
                    errors.append(f"{name}: region intersects but does not contain {s['text']!r}; inspect clipping/box")
            if args.crop_dir:
                args.crop_dir.mkdir(parents=True, exist_ok=True)
                page.get_pixmap(matrix=pymupdf.Matrix(2, 2), colorspace=pymupdf.csGRAY, clip=region).save(
                    args.crop_dir / f"{name}.png")
        for issue in errors:
            print(f"CHECK: {issue}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
