#!/usr/bin/env bash
# Run from the delivery root (also the working directory of the document builder).
set -euo pipefail
outdir=$(mktemp -d)
trap 'rm -rf "$outdir"' EXIT
export TEXINPUTS="$PWD/venue//:$PWD:${TEXINPUTS:-}"
export BIBINPUTS="$PWD:${BIBINPUTS:-}"
latexmk -norc -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir="$outdir" paper/main.tex
cp -- "$outdir/main.pdf" paper.pdf
