#!/usr/bin/env bash
# Build the manuscript without changing the supplied bibliography or data.
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=$PWD
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
for item in template.tex cvpr.sty ieeenat_fullname.bst displays figures; do
  ln -s -- "$root/$item" "$stage/$item"
done
# The source BibTeX file has extra standalone commas after some fields.
# Remove only those redundant separators in the temporary build copy.
awk '/^[[:space:]]*,[[:space:]]*$/ && prev ~ /,[[:space:]]*$/ {next} {print; if (NF) prev=$0}' \
  references.bib > "$stage/references.bib"
mkdir -p -- "$root/build"
(
  cd -- "$stage"
  latexmk -pdf -interaction=nonstopmode -halt-on-error template.tex
) > "$root/build/template.build.log" 2>&1 || {
  tail -60 "$root/build/template.build.log" >&2
  exit 1
}
cp -- "$stage/template.pdf" "$root/build/template.pdf"
printf 'Built %s\n' "$root/build/template.pdf"
