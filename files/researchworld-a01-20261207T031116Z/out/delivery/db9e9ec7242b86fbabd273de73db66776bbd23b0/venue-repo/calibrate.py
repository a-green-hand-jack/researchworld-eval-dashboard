#!/usr/bin/env python3
"""Count abstract tokens, numbered floats and references in four fixed-format PDFs."""

import argparse
import csv
import hashlib
import pathlib
import re
import subprocess
import sys
import urllib.request


SOURCES = {
    "bootstrap-proc": (
        "https://proceedings.neurips.cc/paper_files/paper/2020/file/"
        "f3ada80d5c4ee70142b17b8192b2958e-Paper.pdf",
        "d6a3c810134ffdddabe827689499cf5b4802227a381fe09795f637263af2f97d",
    ),
    "elucidating-proc": (
        "https://proceedings.neurips.cc/paper_files/paper/2022/file/"
        "a98846e9d9cc01cfb87eb694d946ce6b-Paper-Conference.pdf",
        "dfc1e011f88510c5f8123adb3409e3b9b7f3a126495a6db8faf73d21977e0a77",
    ),
    "diffusion-forcing-arxiv": (
        "https://arxiv.org/pdf/2407.01392v3",
        "0e9d19bc3efd868ac1900e7c7cc09552bb265ff29790c6588e3c12023c481bdf",
    ),
    "self-forcing-arxiv": (
        "https://arxiv.org/pdf/2506.08009v2",
        "4374996e5afedccea389065da9371662f7ba04ec8e635aa4eacb3e1781043169",
    ),
}


def measure(path):
    text = subprocess.check_output(
        ["pdftotext", "-enc", "UTF-8", "-layout", str(path), "-"], text=True
    )
    abstract = re.search(
        r"^ *Abstract *\n(.*?)^ *1 +Introduction", text, re.M | re.S
    ).group(1)
    abstract = abstract.split("Project website:")[0]
    abstract = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "-", abstract)
    abstract = re.sub(r"\bGitHub\.3\b", "GitHub", abstract)
    words = re.findall(r"[^\W_]+(?:[-’'.][^\W_]+)*", abstract)
    refs = re.search(r"(?:^|(?<=\f))[ \t]*References[ \t]*$", text, re.M)
    main = text[: refs.start()]
    # Captions sometimes start next to prose in -layout output; count distinct labels.
    displays = set(re.findall(r"\b(Figure|Table)\s+(\d+)\s*:", main))
    labels = re.findall(r"^\s*\[(\d+)\]\s", text[refs.end():], re.M)
    # In these PDFs the bibliography starts at [1] and is numbered consecutively.
    # Later references from the appendix, if any, restart or cite earlier entries.
    bib = 0
    for n in map(int, labels):
        if n != bib + 1:
            break
        bib = n
    if not words or not displays or not bib:
        raise ValueError(f"incomplete extraction: {path}")
    return [
        len(words), main.count("\f") + 1,
        sum(kind == "Figure" for kind, _ in displays),
        sum(kind == "Table" for kind, _ in displays),
        bib,
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-dir", type=pathlib.Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="download exact PDFs if missing")
    args = parser.parse_args()
    args.pdf_dir.mkdir(exist_ok=True, parents=True)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["id", "abstract_tokens", "references_start_page", "main_figures", "main_tables", "bibliography_entries"])
    for key, (url, sha256) in SOURCES.items():
        path = args.pdf_dir / (key + ".pdf")
        fetch = not path.exists() and args.fetch
        if fetch:
            with urllib.request.urlopen(url, timeout=45) as response:
                data = response.read()
        else:
            data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValueError(f"SHA-256 mismatch: {path}")
        if fetch:
            path.write_bytes(data)
        out.writerow([key, *measure(path)])


if __name__ == "__main__":
    main()
