#!/bin/bash
# Download the two public graphs into ../data_raw/ and verify their SHA-256 hashes (values from data.md).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/data_raw/stanford" "$ROOT/data_raw/egofb"
curl -sSL -o "$ROOT/data_raw/stanford/socfb-Stanford3.zip" https://nrvis.com/download/data/socfb/socfb-Stanford3.zip
echo "b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d  $ROOT/data_raw/stanford/socfb-Stanford3.zip" | sha256sum -c -
(cd "$ROOT/data_raw/stanford" && unzip -o -q socfb-Stanford3.zip)
curl -sSL -o "$ROOT/data_raw/egofb/facebook_combined.txt.gz" https://snap.stanford.edu/data/facebook_combined.txt.gz
echo "125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7  $ROOT/data_raw/egofb/facebook_combined.txt.gz" | sha256sum -c -
