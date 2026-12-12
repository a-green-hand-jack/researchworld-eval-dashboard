#!/bin/sh
# Usage: fetch_pdfs.sh corpus_list.tsv OUT_DIR   -> OUT_DIR/01.pdf ... in list order (PMLR camera-ready PDFs)
i=0
while IFS="$(printf '\t')" read -r kind vol title url; do
  i=$((i+1)); curl -sfL -o "$2/$(printf %02d $i).pdf" "$url"
done < "$1"
