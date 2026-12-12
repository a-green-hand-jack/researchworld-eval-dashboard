#!/bin/sh
# local build identical to .forgejo/document.json; prints undefined macros, missing references and the page count
cd "$(dirname "$0")/.." && TEXINPUTS=../template//: BIBINPUTS=.: BSTINPUTS=../template//: latexmk -g -pdf -interaction=nonstopmode main.tex >/tmp/lm.log 2>&1
grep -n "Undefined control\|^! \|LaTeX Warning: .*undefined\|Citation.*undefined\|Overfull" /tmp/lm.log | head -${1:-40}
pdfinfo main.pdf | grep Pages
