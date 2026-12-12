#!/usr/bin/env python3
"""Audit font sizes in exhibit regions of the system-built paper.

Usage: python tools/check_placed.py /path/to/document.pdf \
  --region 'figure1@3:72,144,540,392' --min-tex-pt 9

The example region is coordinate syntax only. Page numbers start at 1;
coordinates come from page.rect (origin top-left, PDF points) in PyMuPDF.
Region bounds should include labels and axes, but not the neighboring prose.
Inspect the rendered image as well: text extraction does not detect overlapping
artists, contrast, missing curves, layout or a mis-specified region. Use
--check-fonts for a pdffonts audit, and compare built-from to the integrated revision.
"""

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

import pymupdf

PDF_PT_PER_TEX_PT = 72 / 72.27
PDF_ROUNDOFF_PT = 0.01


@dataclass(frozen=True)
class Region:
    name: str
    page: int
    box: pymupdf.Rect


def region_arg(raw: str) -> Region:
    try:
        name, page_box = raw.rsplit("@", 1)
        page, coords = page_box.split(":", 1)
        page_number = int(page)
        points = [float(x) for x in coords.split(",")]
        if not name.strip() or page_number < 1 or not all(map(math.isfinite, points)):
            raise ValueError
        box = pymupdf.Rect(*points)
        if not box.is_valid or box.is_empty:
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("expected name@page:x0,y0,x1,y1") from exc
    return Region(name, page_number, box)


def positive_number(raw: str) -> float:
    try:
        number = float(raw)
        if math.isfinite(number) and number > 0:
            return number
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a positive finite number")


def region_spans(page: pymupdf.Page, box: pymupdf.Rect) -> list[dict]:
    # get_text(clip=...) may drop glyphs clipped by the box; report any full
    # text span touching the region instead of silently removing edge labels.
    text_dict = page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)
    return [
        span
        for block in text_dict["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        if span["text"].strip() and pymupdf.Rect(span["bbox"]).intersects(box)
    ]


def link_problems(page: pymupdf.Page) -> list[str]:
    problems = []
    for link in page.get_links():
        kind = link["kind"]
        if kind in {pymupdf.LINK_GOTOR, pymupdf.LINK_LAUNCH}:
            problems.append(f"external file action (kind {kind})")
        elif kind == pymupdf.LINK_URI:
            uri = link.get("uri", "")
            try:
                parsed = urlsplit(uri)
            except ValueError:
                problems.append("malformed URI action")
                continue
            if parsed.scheme in {"https", "http"} and not parsed.netloc:
                problems.append("HTTP(S) URI action has no host")
            if parsed.scheme in {"", "file"}:
                problems.append("local or relative URI action")
    return problems


def font_problems(report: str) -> list[str]:
    # pdffonts prints two header lines; parse the row suffix rather than
    # split the type/encoding fields, which can contain spaces.
    errors = []
    for row in report.splitlines()[2:]:
        flags = re.search(r"\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+(\d+)\s+(\d+)\s*$", row)
        if not flags:
            errors.append(f"unrecognized pdffonts row: {row}")
        elif flags[1] != "yes" or re.search(r"\bType 3\b", row[:flags.start()]):
            errors.append(f"non-embedded or Type 3 font: {row}")
    return errors


def log_problems(log: Path) -> list[str]:
    flagged = re.compile(r"Overfull \\[hv]box|(?:Citation|Reference).*undefined|^! ", re.IGNORECASE)
    engine_banner = re.compile(r"^This is (?:pdfTeX|XeTeX|Lua(?:HB)?TeX|TeX)\b")
    lines = log.read_text(errors="replace").splitlines()
    last = max((i for i, line in enumerate(lines) if engine_banner.match(line)), default=0)
    return [f"{log.name}:{i}: {line}" for i, line in enumerate(lines[last:], last + 1) if flagged.search(line)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--region", action="append", type=region_arg, default=[])
    parser.add_argument("--min-tex-pt", type=positive_number)
    parser.add_argument("--log", type=Path, help="optional log from the same system build (last TeX pass)")
    parser.add_argument("--check-fonts", action="store_true", help="check font types and embedding using pdffonts")
    args = parser.parse_args()
    if args.region and args.min_tex_pt is None:
        parser.error("--min-tex-pt required with --region")
    problems = []
    with pymupdf.open(args.pdf) as document:
        for region in args.region:
            if not 1 <= region.page <= len(document):
                problems.append(f"{region.name}: page {region.page} is not in the document")
                continue
            page = document[region.page - 1]
            if not page.rect.contains(region.box):
                problems.append(f"{region.name}: region is not contained in page {region.page}")
                continue
            spans = region_spans(page, region.box * page.derotation_matrix)
            if not spans:
                problems.append(f"{region.name}: no extractable text spans")
                continue
            smallest = min(span["size"] for span in spans) / PDF_PT_PER_TEX_PT
            print(f"{region.name}, page {region.page}: {len(spans)} spans, min {smallest:.3f} TeX pt")
            for span in spans:
                if span["size"] + PDF_ROUNDOFF_PT < args.min_tex_pt * PDF_PT_PER_TEX_PT:
                    problems.append(
                        f"{region.name}, page {region.page}: "
                        f"{span['size'] / PDF_PT_PER_TEX_PT:.3f} TeX pt: {span['text']!r}"
                    )
        for page in document:
            problems.extend(f"page {page.number + 1}: {p}" for p in link_problems(page))
    if args.log:
        problems.extend(log_problems(args.log))
    if args.check_fonts:
        try:
            report = subprocess.run(["pdffonts", str(args.pdf.resolve())], check=True, text=True, capture_output=True)
            problems.extend(font_problems(report.stdout))
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            problems.append(f"pdffonts check did not run successfully: {exc}")
    for problem in problems:
        print(problem)
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
