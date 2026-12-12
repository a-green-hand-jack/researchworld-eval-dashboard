#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source_tex=${1:-manuscript/paper.tex}
output_pdf=${2:-paper.pdf}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export TEXINPUTS="$PWD/venue:"
export BIBINPUTS="$PWD:"
latexmk -norc -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir="$work" "$source_tex"
stem=${source_tex##*/}
stem=${stem%.tex}
test -s "$work/$stem.pdf"
cp -- "$work/$stem.pdf" "$output_pdf"
# Preserve final-pass evidence in the system build log, not in source control.
printf '\n--- BEGIN LATEX FINAL AUX ---\n'
tee < "$work/$stem.aux"
printf '\n--- END LATEX FINAL AUX ---\n--- BEGIN LATEX FINAL LOG ---\n'
tee < "$work/$stem.log"
printf '\n--- END LATEX FINAL LOG ---\n'
