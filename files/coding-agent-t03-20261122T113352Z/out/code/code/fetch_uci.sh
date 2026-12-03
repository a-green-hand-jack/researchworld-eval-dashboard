#!/bin/bash
# Downloads the two UCI datasets into data/raw (run from /work). Expected SHA-256 of the zips are in README.md.
set -e
mkdir -p data/raw && cd data/raw
curl -sSL -O "https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip"
curl -sSL -O "https://archive.ics.uci.edu/static/public/5/arrhythmia.zip"
mkdir -p german arrhythmia
unzip -o -q statlog+german+credit+data.zip -d german
unzip -o -q arrhythmia.zip -d arrhythmia
sha256sum *.zip
