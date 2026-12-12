#!/usr/bin/env python3
"""Export exhibit crops and placed-text inventory from a system-built PDF.

Manifest: {"exhibits": [{"id": "fig:...", "page": 3,
"rect": [x0, y0, x1, y1], "font_floor_pt": 9, "required_text": ["..."]}]}.
Rectangles are PyMuPDF coordinates (points from page top-left), pages are 1-based.
Use separate rectangles for contents and caption if their floors differ. This is
an inspection aid: it cannot declare a visual pass or detect omitted regions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

import pymupdf


def inspect(pdf, built_from, manifest, out, dpi):
    out.mkdir(parents=True, exist_ok=True)
    revision = built_from.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", revision):
        raise ValueError("expected a git revision in the system's built-from stamp")
    with pdf.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    findings, exhibits = [], []
    seen = set()
    rows = json.loads(manifest.read_text(encoding="utf-8"))["exhibits"]
    if not rows:
        raise ValueError("manifest must identify at least one exhibit")
    with pymupdf.open(pdf) as doc:
        for row in rows:
            label, page_n = row["id"], row["page"]
            if re.fullmatch(r"[A-Za-z0-9:_-]+", label) is None or label.replace(":", "_") in seen:
                raise ValueError(f"invalid or duplicate exhibit label {label!r}")
            file_id = label.replace(":", "_")
            seen.add(file_id)
            if type(page_n) is not int or not 1 <= page_n <= len(doc):
                raise ValueError(f"{label}: page not in PDF")
            page = doc[page_n - 1]
            if page.rotation != 0:
                raise ValueError(f"{label}: document page rotation not supported")
            rect = pymupdf.Rect(row["rect"])
            if rect.is_empty or rect not in page.rect:
                raise ValueError(f"{label}: inspection crop leaves the page or is empty")
            text = page.get_text("dict", clip=rect, flags=pymupdf.TEXTFLAGS_TEXT, sort=True)
            spans = [{k: span[k] for k in ("text", "size", "font", "bbox")}
                     for block in text["blocks"] if block["type"] == 0
                     for line in block["lines"]
                     for span in line["spans"] if span["text"].strip()]
            reading = " ".join(" ".join(s["text"] for s in spans).split())
            if not spans:
                findings.append({"id": label, "finding": "no extractable PDF text in crop"})
            floor = row["font_floor_pt"]
            # Matplotlib and TeX may quantize coordinates. Compare to a numerical
            # tolerance only, not a user-visible relaxation of the type standard.
            small = [{"text": s["text"], "size": s["size"], "font": s["font"], "bbox": s["bbox"]}
                     for s in spans if s["size"] < floor - 0.02]
            if small:
                findings.append({"id": label, "finding": "text below placed type floor", "spans": small})
            for needle in row.get("required_text", []):
                if needle not in reading:
                    findings.append({"id": label, "finding": "required text not found by extractor", "text": needle})
            color = out / f"{file_id}.png"
            gray = out / f"{file_id}.gray.png"
            page.get_pixmap(clip=rect, dpi=dpi, colorspace=pymupdf.csRGB, alpha=False).save(color)
            page.get_pixmap(clip=rect, dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False).save(gray)
            exhibits.append({"id": label, "page": page_n, "rect": list(rect), "font_floor_pt": floor,
                             "smallest_extracted_size_pt": min((s["size"] for s in spans), default=None),
                             "spans": spans, "crop_width_in": rect.width / 72,
                             "visible_review": "pending human inspection", "color": color.name, "gray": gray.name})
        result = {"built_from": revision, "pdf_sha256": digest, "dpi": dpi, "total_pages": len(doc),
                  "exhibits": exhibits, "structural_findings": findings}
    (out / "inspection.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{len(exhibits)} crops; {len(findings)} extraction/type findings; visual review still required")
    return int(bool(findings))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("built_from", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dpi", type=int, default=144)
    args = parser.parse_args()
    return inspect(args.pdf, args.built_from, args.manifest, args.out, args.dpi)


if __name__ == "__main__":
    raise SystemExit(main())
