#!/bin/bash
# usage: sync_delivery.sh <paper-repo clone on dev>   copies the delivered paths (code/README.md, code/analysis/, results/) from this repository
set -e
D=$1; R=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$D/code/analysis"
cp "$R/README.md" "$D/code/README.md"
cp "$R/requirements.txt" "$D/code/analysis/"
for d in calppi experiments tests; do rm -rf "$D/code/analysis/$d"; mkdir -p "$D/code/analysis/$d"; tar -C "$R/$d" --exclude=__pycache__ --exclude='*.pyc' -cf - . | tar -C "$D/code/analysis/$d" -xf -; done
rm -rf "$D/results"; mkdir -p "$D/results"
tar -C "$R/results" --exclude=./cells --exclude=./ablKB --exclude=./perrep --exclude=./e2_parts -cf - . | tar -C "$D/results" -xf -
rm -f "$D"/results/*.lock
sed 's#results/##' "$R/.gitattributes" > "$D/results/.gitattributes"   # the large tables are LFS objects in paper-repo too
