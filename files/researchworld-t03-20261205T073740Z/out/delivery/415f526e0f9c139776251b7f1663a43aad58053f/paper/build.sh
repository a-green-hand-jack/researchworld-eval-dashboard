#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
export TEXINPUTS="$root:$root/venue:${TEXINPUTS:-}"
export BIBINPUTS="$root/paper:${BIBINPUTS:-}"
latexmk -pdf -halt-on-error -interaction=nonstopmode -file-line-error \
  -outdir="$build" paper/main.tex
cp -- "$build/main.pdf" manuscript.pdf
