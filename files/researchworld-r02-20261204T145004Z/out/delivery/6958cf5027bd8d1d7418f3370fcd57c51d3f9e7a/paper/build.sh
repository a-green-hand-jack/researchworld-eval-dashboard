#!/usr/bin/env bash
# Compile the paper offline from the release root using TeX Live and latexmk.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$root"
export TEXINPUTS="$root/venue:$root:"
export BIBINPUTS="$root:"
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir="$work" paper/main.tex
cp -- "$work/main.pdf" paper/main.pdf
