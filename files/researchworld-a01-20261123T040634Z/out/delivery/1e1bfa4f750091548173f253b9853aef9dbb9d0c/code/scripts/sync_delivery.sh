#!/bin/sh
# copy code and results into a checkout of paper-repo (dev): code/ and results/ (tables) + results/raw/ (raw run files, gzipped: `gunzip -k results/raw/*.gz` restores them)
set -e
D=${1:?usage: sync_delivery.sh PAPER_REPO_CHECKOUT}
mkdir -p $D/code $D/results/raw
cp -r lbprice scripts tests analysis data_proc data_meta $D/code/
find $D/code -name __pycache__ -prune -exec rm -rf {} +
cp code_docs/*.md $D/code/
for f in ${RAWFILES:-results/*.csv}; do gzip -9 -c $f > $D/results/raw/$(basename $f).gz; done
cp results_tables/* $D/results/ 2>/dev/null || true
cp results/headline.json $D/results/ 2>/dev/null || true
