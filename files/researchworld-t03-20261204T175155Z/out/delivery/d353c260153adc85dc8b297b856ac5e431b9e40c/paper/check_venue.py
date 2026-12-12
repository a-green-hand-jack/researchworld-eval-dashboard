#!/usr/bin/env python3
"""Check the publication-format constraints on an already-built manuscript PDF."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path


PAGE_PREFIX = r"\s*(?:\d+\s+)?"


def text_pages(path: Path) -> list[str]:
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    return text.rstrip("\f\n").split("\f")


def heading_on(pages: list[str], heading: str) -> int:
    pattern = re.compile(rf"^{PAGE_PREFIX}{re.escape(heading)}\s*$", re.M)
    matches = [i for i, page in enumerate(pages) if pattern.search(page)]
    if len(matches) != 1:
        raise ValueError(f"expected one {heading!r} heading, found {len(matches)}")
    return matches[0]


def abstract_words(first_page: str) -> int:
    abstract = re.search(rf"^{PAGE_PREFIX}Abstract\s*$", first_page, re.M)
    intro = re.search(rf"^{PAGE_PREFIX}1\s+Introduction\s*$", first_page, re.M)
    if not abstract or not intro or abstract.end() >= intro.start():
        raise ValueError("expected abstract and introduction in that order on page 1")
    text = first_page[abstract.end():intro.start()]
    text = re.sub(r"(?m)^\s*\d+\s{2,}", " ", text)
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
    return len(re.findall(r"\b[\w]+(?:[-'’][\w]+)*\b", text))


def check(path: Path) -> str:
    if path.stat().st_size > 50_000_000:
        raise ValueError("PDF exceeds 50 MB")
    pages = text_pages(path)
    info = subprocess.check_output(["pdfinfo", "-f", "1", "-l", str(len(pages)), str(path)], text=True)
    sizes = re.findall(r"^Page(?:\s+\d+)?\s+size:\s+([\d.]+) x ([\d.]+) pts", info, re.M)
    if len(sizes) != len(pages) or any((float(w), float(h)) != (612, 792) for w, h in sizes):
        raise ValueError("all pages must be US Letter")
    refs = heading_on(pages, "References")
    checklist = heading_on(pages, "NeurIPS Paper Checklist")
    # The manuscript forces a page break before References, so the zero-based
    # page of this heading is the number of content pages.
    if not 0 < refs <= 9 or checklist <= refs:
        raise ValueError("expected at most nine content pages, then references and checklist")
    words = abstract_words(pages[0])
    if not 0 < words <= 180:
        raise ValueError(f"expected an abstract of at most 180 words, found {words}")
    answers = re.findall(rf"^{PAGE_PREFIX}Answer:\s+\[(Yes|No|N/A)\]", "\n".join(pages[checklist:]), re.M)
    if len(answers) != 16:
        raise ValueError(f"expected 16 checklist answers, found {len(answers)}")
    fonts = subprocess.check_output(["pdffonts", str(path)], text=True).splitlines()[2:]
    for line in fonts:
        cols = line.split()
        if len(cols) < 7 or cols[-5] != "yes" or ("Type 1" not in line and "TrueType" not in line):
            raise ValueError(f"noncompliant font: {line}")
    return f"{refs} content pages; {words} abstract words; {len(answers)} checklist answers; compliant PDF fonts."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        print(check(args.pdf))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        parser.exit(1, f"{e}\n")


if __name__ == "__main__":
    main()
