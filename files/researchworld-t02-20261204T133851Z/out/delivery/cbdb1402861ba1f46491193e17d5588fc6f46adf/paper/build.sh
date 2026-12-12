#!/usr/bin/env bash
# Build the release PDF from the checked-in LaTeX sources and official style.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

# latexmk can run BibTeX from its temporary output directory.
export TEXINPUTS="$root/venue//:$root:${TEXINPUTS-}:"
export BIBINPUTS="$root:${BIBINPUTS-}:"
export BSTINPUTS="$root/venue//:${BSTINPUTS-}:"
latexmk -norc -pdf -halt-on-error -file-line-error -interaction=nonstopmode \
  -outdir="$work" -jobname=paper paper/main.tex
install -m 0644 "$work/paper.pdf" "$root/paper.pdf"
