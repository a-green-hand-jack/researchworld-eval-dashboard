#!/bin/bash
# Copy the delivered subset of this repository into DEST (= code/ of the delivery root).
# Usage: exp/deliver_code.sh DEST.  Left out: results/**/rec_rep*.parquet (raw per-prediction records, ~350 MB; regenerate with the
# commands in REPRODUCE.md), __pycache__, git metadata.
set -e
cd "$(dirname "$0")/.."
D=$1; mkdir -p "$D"
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' --exclude 'rec_rep*.parquet' --exclude 'e1_shard*.parquet' \
  src exp tests figdata results PRIMARY_COMPARISONS.md REPRODUCE.md "$D"/
mkdir -p "$D"/data
# only the MTEB tables (CC0-1.0) are redistributed; the generative-LLM matrices (no licence stated at the source) are rebuilt by src/build_*.py
cp data/SOURCES.md data/mteb_long.parquet data/mteb_models.parquet "$D"/data/
cp code_README.md "$D"/README.md
du -sh "$D"
