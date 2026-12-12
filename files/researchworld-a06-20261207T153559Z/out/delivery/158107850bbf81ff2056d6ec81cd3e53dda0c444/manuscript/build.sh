#!/bin/sh
# Run from the release root with TeX Live (pdfLaTeX, latexmk and BibTeX).
set -eu
out=$(mktemp -d .paper-build.XXXXXXXX)
trap 'rm -rf "$out"' EXIT
export TEXINPUTS="$PWD/format:${TEXINPUTS:-}:"

latexmk -silent -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
    -outdir="$out" -jobname=paper manuscript/paper.tex || {
    status=$?
    # Silent latexmk reports an exit status but can hide the actual TeX error.
    if [ -s "$out/paper.log" ]; then
        printf '\n--- PDFLATEX FAILURE (final log excerpt) ---\n' >&2
        tail -n 60 "$out/paper.log" >&2
    fi
    if [ -s "$out/paper.blg" ]; then
        printf '\n--- BIBTEX LOG (final excerpt) ---\n' >&2
        tail -n 30 "$out/paper.blg" >&2
    fi
    exit "$status"
}

# Preserve the exact final-pass evidence inside the capped system build log.
# Compression keeps early, transient warnings from burying the final pass.
for suffix in aux log; do
    printf '\n--- BEGIN PAPER %s (gzip/base64) ---\n' "$suffix"
    gzip -c "$out/paper.$suffix" | base64
    printf '%s\n' "--- END PAPER $suffix ---"
done
awk '/Warning:|^Overfull|^Output written/' "$out/paper.log"
mv "$out/paper.pdf" paper.pdf
