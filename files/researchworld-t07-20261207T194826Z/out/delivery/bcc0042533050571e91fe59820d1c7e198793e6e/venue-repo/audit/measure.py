#!/usr/bin/env python3
"""Count caption IDs, numbered citation entries, and section page spans in audited PDFs.

Input: directory with the five PDFs named in ACCEPTED.md. Requires Poppler pdftotext.
This is a corpus audit, not a generic venue compliance or LaTeX parser.
"""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess


APPENDIX_HEADINGS = {
    "149710": r"^[ \t]*A[ \t]+Proofs[ \t]*$",
    "148791": r"^[ \t]*A[ \t]+Literature Review[ \t]*$",
    "robust-gp": r"^[ \t]*A[ \t]+Additional experiments[ \t]*$",
    "radon": r"^[ \t]*Appendix / Supplementary Material[ \t]*$",
    "qep": r"^[ \t]*A[ \t]+Calculations[ \t]*$",
}


def audit(pdf: Path, appendix_heading: str) -> tuple:
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    output = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    pages = output.rstrip("\f\n").split("\f")
    text = "\f\n".join(pages)

    def match(pattern: str, start: int = 0):
        return re.compile(pattern, re.M).search(text, start)

    def page(index: int) -> int:
        return 1 + text.count("\f", 0, index)

    refs = match(r"^[ \t]*References[ \t]*$")
    appendix = match(appendix_heading, refs.end())
    checklist = match(r"^[ \t]*NeurIPS (?:Paper )?Checklist[ \t]*$", refs.end())
    intro = match(r"^[ \t]*1[ \t]+Introduction[ \t]*$")
    intro_end = match(r"^[ \t]*2[ \t]+[A-Z]", intro.end())
    abstract = match(r"^[ \t]*Abstract[ \t]*$")
    abstract_end = match(r"^[ \t]*Keywords:", abstract.end())
    abstract_text = text[abstract.end():min(abstract_end.start(), intro.start()) if abstract_end else intro.start()]
    # Approximate prose word count: join end-of-line hyphenation, then count alphabetic tokens.
    abstract_text = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "", abstract_text)
    abstract_words = len(re.findall(r"\b[^\W\d_]+(?:[-’'][^\W\d_]+)*\b", abstract_text))
    biblio_end = min(h.start() for h in (appendix, checklist) if h)
    main = text[:refs.start()]
    captions = {
        kind: set(map(int, re.findall(rf"\b{kind}\s+(\d+):", main)))
        for kind in ("Figure", "Table")
    }
    assert all(ids == set(range(1, len(ids) + 1)) for ids in captions.values())
    ref_ids = list(map(int, re.findall(r"(?m)^[ \t]*\[(\d+)\][ \t]+\S", text[refs.end():biblio_end])))
    assert ref_ids == list(range(1, len(ref_ids) + 1))
    # Numeric citations only; Q-EP includes labels such as [PINN 37, 49].
    groups = re.findall(r"\[([A-Za-z0-9, \n-]+)\]", text[intro.end():intro_end.start()])
    intro_ids = {int(num) for group in groups for num in re.findall(r"\b\d+\b", group)}
    assert intro_ids <= set(ref_ids)
    appendix_last = page(checklist.start()) - 1 if checklist and checklist.start() > appendix.start() else len(pages)
    return (pdf.name, abstract_words, len(captions["Figure"]), len(captions["Table"]), len(ref_ids), len(intro_ids),
            page(refs.start()), f"{page(appendix.start())}-{appendix_last}",
            page(checklist.start()) if checklist else "none", len(pages), digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_dir", type=Path)
    args = parser.parse_args()
    print("file\tapprox_abstract_words\tfigures\ttables\tbib_entries\tintro_cited\trefs_page\tappendix_pages\tchecklist_page\tpages\tsha256")
    for key, heading in APPENDIX_HEADINGS.items():
        print(*audit(args.pdf_dir / f"{key}.pdf", heading), sep="\t")


if __name__ == "__main__":
    main()
