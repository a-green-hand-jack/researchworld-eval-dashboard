"""Measure typography-sample counts; PyMuPDF required. Pass a directory of papers.

Expected filenames: 2020.pdf, 2021.pdf, 2022.pdf, 2024.pdf. Fetch only the four
explicitly named proceedings PDFs linked in ACCEPTED-PAPERS.md.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re

import pymupdf


CAPTION = re.compile(r"\b(Figure|Table)\s+(\d+)\s*:")
REFERENCES = re.compile(r"^References\s*$", re.M)
END_REFERENCES = re.compile(r"^A\s+Appendix\b|^NeurIPS Paper Checklist\b", re.M)
FRONT_MATTER = re.compile(r"^Abstract\s*\n(.*?)^1\s+Introduction\b", re.M | re.S)
ABSTRACT_NONPROSE = re.compile(r"^(?:∗Corresponding author\.|\d+th Conference on Neural Information Processing Systems[^\n]*)\s*$", re.M)


def audit(path):
    raw = path.read_bytes()
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        pages = [p.get_text() for p in doc]
    ref_page = next(i for i, page in enumerate(pages) if REFERENCES.search(page))
    pre, post = REFERENCES.split(pages[ref_page], maxsplit=1)
    main = "\n".join([*pages[:ref_page], pre])
    bib = END_REFERENCES.split("\n".join([post, *pages[ref_page + 1:]]), maxsplit=1)[0]
    ref_numbers = sorted(set(map(int, re.findall(r"^\[(\d+)\]", bib, re.M))))
    assert ref_numbers == list(range(1, max(ref_numbers) + 1)), path
    counts = {label: len({n for kind, n in CAPTION.findall(main) if kind == label})
              for label in ("Figure", "Table")}
    abstract = FRONT_MATTER.search(main).group(1)
    abstract = ABSTRACT_NONPROSE.sub("", abstract)
    abstract = re.sub(r"(?<=\w)-\n(?=\w)", "", abstract)
    words = sum(bool(re.search(r"[\w]", w)) for w in abstract.split())
    appendix_pages = [i + 1 for i, text in enumerate(pages) if re.search(r"^A\s+Appendix\b", text, re.M)]
    checklist_pages = [i + 1 for i, text in enumerate(pages) if re.search(r"^NeurIPS Paper Checklist\b", text, re.M)]
    return (path.stem, sha256(raw).hexdigest(), len(pages), ref_page + 1,
            counts["Figure"], counts["Table"], len(ref_numbers), words,
            appendix_pages, checklist_pages)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    print("year sha256 PDF-pages ref-start figures tables bibliography abstract-words≈ appendix-start checklist-start")
    for year in (2020, 2021, 2022, 2024):
        print(*audit(args.directory / f"{year}.pdf"))


if __name__ == "__main__":
    main()
