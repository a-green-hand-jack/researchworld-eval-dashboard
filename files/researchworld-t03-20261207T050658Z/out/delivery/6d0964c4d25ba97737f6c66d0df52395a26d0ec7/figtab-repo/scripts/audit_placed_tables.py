#!/usr/bin/env python3
"""Check the rendered numeric token order in unscaled booktabs body rows.

Target is a system-built PDF. Inspect layout and caption meanings separately.
The source inventory and placement manifest are pinned by the review record.
This intentionally does not cover arbitrary TeX, subtables or wrapped rows.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

import pymupdf


TOKENS = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")


def tokens(text):
    normalized = re.sub(r"−\s*", "-", text.replace("$", ""))
    # CM decimal digits and the decimal point may be separate PDF spans.
    normalized = re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", normalized)
    return TOKENS.findall(normalized)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("source_map", type=Path, help="JSON exhibit label -> tabular path relative to --root")
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    requested = json.loads(args.manifest.read_text())["exhibits"]
    source_map = json.loads(args.source_map.read_text())
    found = {r["id"] for r in requested if r["id"].startswith("tab:")}
    if set(source_map) != found:
        raise ValueError(f"wrong table source-map roster: {set(source_map) ^ found}")
    findings, rows, count = [], 0, 0
    observed = {}
    with pymupdf.open(args.pdf) as d:
        for ex in requested:
            if ex["id"] not in found:
                continue
            label = ex["id"]
            page_weights = d[ex["page"] - 1]
            clip = pymupdf.Rect(ex["rect"])
            rules = sorted(l["rect"].y0 for l in page_weights.get_drawings()
                           if l["rect"] in clip and l["rect"].width > 0.8 * clip.width
                           and l["rect"].height < 0.03 and 0.30 < l["width"] < 1.20)
            if len(rules) != 3:
                raise ValueError(f"{label}: expected top, mid and bottom rule; saw {rules}")
            clip.y0, clip.y1 = rules[1] + .05, rules[2] - .05
            body = defaultdict(list)
            for b in page_weights.get_text("dict", clip=clip, flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                for l in b.get("lines", ()):
                    for s in l["spans"]:
                        x, y = s["origin"]
                        body[round(y, 1)].append((x, s["text"]))
            pdf_rows = [tokens(" ".join(span[1] for span in sorted(body[baseline]))) for baseline in sorted(body)]
            source = (args.root / source_map[label]).read_text(encoding="utf-8")
            src_rows = [tokens(line) for line in source.split(r"\midrule", 1)[1].split(r"\bottomrule", 1)[0].splitlines()
                        if " & " in line and line.rstrip().endswith(r"\\")]
            if src_rows != pdf_rows:
                findings.append({"id": label, "page": ex["page"], "expected": src_rows, "seen": pdf_rows})
            observed[label] = {"page": ex["page"], "rendered_rows": len(pdf_rows),
                               "decimal_tokens": sum(map(len, pdf_rows)), "all_rows_match": src_rows == pdf_rows}
            rows += len(pdf_rows)
            count += sum(map(len, pdf_rows))
    with args.pdf.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    report = {"pdf_sha256": digest, "tables": observed, "rows_scanned": rows,
              "decimal_tokens_scanned": count, "findings": findings}
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{len(observed)} tables, {rows} visible rows, {count} visible numeric tokens, {len(findings)} row-order findings")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
