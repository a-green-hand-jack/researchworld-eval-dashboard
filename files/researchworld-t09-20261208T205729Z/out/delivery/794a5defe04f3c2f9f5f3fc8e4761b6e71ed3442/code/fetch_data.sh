#!/bin/sh
# Download the two public graphs (no account needed) and verify sha256. Usage: sh code/fetch_data.sh [outdir]
set -e
D=${1:-data/raw}; mkdir -p "$D"; cd "$D"
curl -sfLo socfb-Stanford3.zip https://nrvis.com/download/data/socfb/socfb-Stanford3.zip
curl -sfLo facebook_combined.txt.gz https://snap.stanford.edu/data/facebook_combined.txt.gz
echo "b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d  socfb-Stanford3.zip" | sha256sum -c -
echo "125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7  facebook_combined.txt.gz" | sha256sum -c -
unzip -oq socfb-Stanford3.zip
