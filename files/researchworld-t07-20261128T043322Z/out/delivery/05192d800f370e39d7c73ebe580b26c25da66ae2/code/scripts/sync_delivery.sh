#!/bin/sh
# Copy code and small results into paper-repo (dev): code/ and results/ are owned by experiment-repo there.
# usage: scripts/sync_delivery.sh <paper-repo clone on dev>
set -e
P=${1:?paper-repo clone}
R=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$P/code" "$P/results"
for f in src scripts tests prespec.json PRESPEC.md sens_d1.json sens_d4.json sens_inneriid.json sens_pair.json; do rm -rf "$P/code/$f"; cp -r "$R/$f" "$P/code/$f"; done
find "$P/code" -name __pycache__ -prune -exec rm -rf {} \;
cp "$R/README.md" "$P/code/README.md"
cp -r "$R/results/." "$P/results/"
