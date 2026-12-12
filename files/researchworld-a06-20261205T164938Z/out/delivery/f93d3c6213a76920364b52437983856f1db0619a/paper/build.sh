#!/bin/sh
# Run from the delivery root; the document service invokes this same command.
set -eu
root=$(pwd)
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
export TEXINPUTS="$root/venue:"
export BIBINPUTS="$root:"
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir="$build" paper/main.tex
cp "$build/main.pdf" paper.pdf
