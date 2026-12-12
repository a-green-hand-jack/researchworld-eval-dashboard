#!/bin/sh
# Build from the repository root so all manuscript inputs are root-relative.
set -eu
cd "$(dirname "$0")/.."
staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT

# Keep the official style intact. The trailing colon preserves TeX's defaults;
# BibTeX may run from the staging directory rather than from the source root.
TEXINPUTS="$PWD/venue:" BIBINPUTS="$PWD:" \
  latexmk -norc -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir="$staging" -jobname=paper manuscript/main.tex
cp "$staging/paper.pdf" paper.pdf
