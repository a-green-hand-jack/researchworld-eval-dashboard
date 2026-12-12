#!/usr/bin/env bash
# Download the two public graphs into data/ and verify SHA-256 (values from the task's data.md).
set -euo pipefail
D="$(cd "$(dirname "$0")/.." && pwd)/data"; mkdir -p "$D"; T="$(mktemp -d)"
curl -fsSL -o "$T/s.zip" https://nrvis.com/download/data/socfb/socfb-Stanford3.zip
echo "b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d  $T/s.zip" | sha256sum -c -
unzip -o -q "$T/s.zip" socfb-Stanford3.mtx -d "$D"
curl -fsSL -o "$T/f.gz" https://snap.stanford.edu/data/facebook_combined.txt.gz
echo "125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7  $T/f.gz" | sha256sum -c -
gunzip -c "$T/f.gz" > "$D/facebook_combined.txt"
rm -rf "$T"; ls -la "$D"
