#!/bin/bash
# Builds paper/main.pdf offline from the sources of this revision.
# Template files come from venue/, figures and tables from figures/, references from bib/.
set -e
cd "$(dirname "$0")"
export TEXINPUTS=../venue//:../figures//:
export BIBINPUTS=../bib//:
export BSTINPUTS=../venue//:
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
