#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$PWD
export TEXINPUTS="$root/format:$root/paper:$root:"
export BSTINPUTS="$root/format:"
export BIBINPUTS="$root/paper:$root:"
build_dir=$(mktemp -d)
trap 'rm -rf "$build_dir"' EXIT
latexmk -norc -pdf -halt-on-error -interaction=nonstopmode -outdir="$build_dir" -jobname=paper paper/main.tex
cp "$build_dir/paper.pdf" "$root/paper.pdf"
