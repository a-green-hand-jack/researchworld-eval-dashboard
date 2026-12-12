#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export TEXINPUTS="$PWD/venue:$PWD/manuscript:"
export BIBINPUTS="$PWD/manuscript:"
mkdir -p build
latexmk -norc -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
    -outdir=build -jobname=paper manuscript/main.tex
cp -- build/paper.pdf paper.pdf
