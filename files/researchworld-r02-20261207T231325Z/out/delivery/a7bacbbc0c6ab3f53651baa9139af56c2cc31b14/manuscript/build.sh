#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export TEXINPUTS="$PWD/venue:${TEXINPUTS:-}"
export BIBINPUTS="$PWD${BIBINPUTS:+:$BIBINPUTS}:"
mkdir -p build
trap 'status=$?; if [[ -f build/paper.log ]]; then tail -n 100 build/paper.log >&2; fi; exit "$status"' ERR
latexmk -norc -pdf -silent -halt-on-error -interaction=nonstopmode \
    -file-line-error -pdflatex='pdflatex -no-shell-escape %O %S' \
    -outdir=build manuscript/paper.tex

# Make the converged compiler evidence available alongside the system PDF.
# These are build diagnostics, not part of the manuscript or the output PDF.
if [[ ${REPORT_TEX_AUDIT:-0} == 1 ]]; then
    for path in build/paper.aux build/paper.log; do
        printf '\n--- BEGIN %s ---\n' "$path"
        cat -- "$path"
        printf '\n--- END %s ---\n' "$path"
    done
fi
