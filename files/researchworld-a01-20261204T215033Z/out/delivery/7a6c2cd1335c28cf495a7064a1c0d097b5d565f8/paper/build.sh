#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
export TEXINPUTS="$root/venue//:$root:${TEXINPUTS:-}"
export BIBINPUTS="$root:${BIBINPUTS:-}"
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=.paper-build -jobname=paper paper/main.tex
cp .paper-build/paper.pdf paper.pdf
