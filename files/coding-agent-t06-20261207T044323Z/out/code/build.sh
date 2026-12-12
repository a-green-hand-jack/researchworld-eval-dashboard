#!/bin/sh
# Compile the authored NeurIPS paper using existing generated displays.
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$here/build"
cd "$here/paper"
export SOURCE_DATE_EPOCH=1796619000 FORCE_SOURCE_DATE=1
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=../build main.tex
cp ../build/main.pdf ../paper.pdf.tmp
mv ../paper.pdf.tmp ../paper.pdf
