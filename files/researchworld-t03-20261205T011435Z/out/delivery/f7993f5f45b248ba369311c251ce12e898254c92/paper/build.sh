#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")/.."
root=$PWD
build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

# latexmk runs BibTeX from the auxiliary-output directory.
export TEXINPUTS="$root:$root/venue:${TEXINPUTS:-}"
export BIBINPUTS="$root/references:${BIBINPUTS:-}"
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -Werror \
    -outdir="$build_dir" -jobname=paper paper/main.tex
cp -- "$build_dir/paper.pdf" paper/paper.pdf
