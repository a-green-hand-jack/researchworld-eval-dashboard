#!/usr/bin/env bash
# Run from the delivery root. The system publishes only the PDF and build log.
set -euo pipefail

root=$PWD
work=$(mktemp -d "$root/.paper-build.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
export TEXINPUTS="$root/venue:$root:${TEXINPUTS:-}:"
export BIBINPUTS="$root:${BIBINPUTS:-}:"

latexmk -norc -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
    -pdflatex='pdflatex -no-shell-escape %O %S' \
    -outdir="$work" -jobname=paper manuscript/paper.tex
cp "$work/paper.pdf" paper.pdf
sha256sum paper.pdf

# Preserve the actual final-pass diagnostics for reproducible audit without
# committing generated TeX files or compiling a second candidate PDF locally.
for file in paper.aux paper.log; do
    printf '\n--- BEGIN %s gzip+base64 ---\n' "$file"
    gzip -cn "$work/$file" | base64
    printf -- '--- END %s gzip+base64 ---\n' "$file"
done
