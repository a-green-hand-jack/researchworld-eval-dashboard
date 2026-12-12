#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
export TEXINPUTS="$root/venue/:${TEXINPUTS:-}:"
export BSTINPUTS="$root/venue/:${BSTINPUTS:-}:"
export BIBINPUTS="$root/:${BIBINPUTS:-}:"

mkdir -p .build/paper
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=.build/paper -jobname=paper paper/main.tex

pdf=.build/paper/paper.pdf
bytes=$(wc -c < "$pdf")
if (( bytes >= 10000000 )); then
  printf 'PDF exceeds the review size limit: %s bytes\n' "$bytes" >&2
  exit 1
fi
cp "$pdf" paper.pdf
