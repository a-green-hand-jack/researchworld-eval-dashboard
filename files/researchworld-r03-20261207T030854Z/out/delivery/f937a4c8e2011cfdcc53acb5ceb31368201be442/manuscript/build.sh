#!/bin/sh
# Run at the release root; no network access or analysis rerun is needed.
set -eu

source=manuscript/paper.tex
style=venue/neurips_2026.sty
out=manuscript/build
if [ ! -f "$source" ] || [ ! -f "$style" ]; then
    printf '%s\n' "Run from a complete release tree containing $source and $style." >&2
    exit 1
fi

mkdir -p "$out"
TEXINPUTS="$PWD/venue//:" BIBINPUTS="$PWD:" latexmk -norc -pdf \
    -interaction=nonstopmode -halt-on-error -file-line-error \
    -outdir="$out" "$source"
cp "$out/paper.pdf" paper.pdf

# The document service preserves stdout with the PDF. Mark the converged files
# so reviewers can check the same build's labels and warnings without rebuilding.
for ext in aux log; do
    printf '\n--- BEGIN FINAL %s ---\n' "$ext"
    awk '1' "$out/paper.$ext"
    printf '%s\n' "--- END FINAL $ext ---"
done
