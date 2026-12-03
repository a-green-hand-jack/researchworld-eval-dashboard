#!/bin/bash
# usage: scripts/deliver.sh <delivery-root>   copies the code, README and results into the delivered layout (code/, results/, README.md)
set -e
src="$(cd "$(dirname "$0")/.." && pwd)"; dst="$1"
mkdir -p "$dst/code" "$dst/results"
for p in gatesim experiments analysis scripts; do rsync -a --delete --exclude __pycache__ "$src/$p/" "$dst/code/$p/"; done
cp "$src/PREREG.md" "$src/requirements.txt" "$dst/code/"
cp "$src/README.md" "$dst/README.md"
rsync -a --delete --exclude 'e01/*.npz' --exclude '*.partial.csv' "$src/results/" "$dst/results/"
