#!/usr/bin/env python3
"""Check the physical text size of a single exhibit (standalone or placed).

For a placed exhibit, pass a one-based page and its box in top-origin PDF
points (1/72 in). Exclude the surrounding paper text/caption unless it is part
of the check. Inspect the page visually too: this cannot certify that every
intended label survived composition, or that a label fits its panel.
"""

import argparse
import math
from pathlib import Path

import pymupdf


def audit(path, page_number, clip, minimum, expected):
    with pymupdf.open(path) as doc:
        if not 1 <= page_number <= len(doc):
            raise ValueError(f"no page {page_number}")
        page = doc[page_number - 1]
        if page.rotation:
            raise ValueError("expected an unrotated page")
        region = page.rect if clip is None else pymupdf.Rect(clip)
        if region.is_empty or not page.rect.contains(region):
            raise ValueError(f"invalid exhibit box {region}; page is {page.rect}")
        spans = [
            span
            for block in page.get_text("dict", clip=region, flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
            for line in block.get("lines", ())
            for span in line["spans"]
            if span["text"].strip()
        ]

    print(f"{path}, p. {page_number}: box {region.width:g} × {region.height:g} PDF pt")
    if not spans:
        print("FAIL: no selectable exhibit text in the box")
        return 1
    text = " ".join(" ".join(span["text"].split()) for span in spans)
    small = [span for span in spans if span["size"] < minimum - 0.01]
    absent = [phrase for phrase in expected if " ".join(phrase.split()) not in text]
    fonts = ", ".join(sorted({span["font"] for span in spans}))
    print(f"  {len(spans)} spans; smallest {min(s['size'] for s in spans):.2f} PDF pt; {fonts}")
    for span in small:
        print(f"  FAIL: {span['size']:.2f} PDF pt < {minimum:g}: {span['text']!r}")
    for phrase in absent:
        print(f"  FAIL: expected selectable label not found: {phrase!r}")
    return int(bool(small or absent))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--clip", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--min-size", required=True, type=float, help="minimum in PDF pt (1/72 in)")
    parser.add_argument("--expect", action="append", default=[], help="expected label text; repeatable")
    args = parser.parse_args()
    if not math.isfinite(args.min_size) or args.min_size <= 0:
        parser.error("--min-size must be finite and positive")
    if args.clip and not all(math.isfinite(x) for x in args.clip):
        parser.error("--clip coordinates must be finite")
    try:
        return audit(args.pdf, args.page, args.clip, args.min_size, args.expect)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
