#!/usr/bin/env bash
# Copy only recipient artifacts. Upstream inputs and duplicate working shards stay out of ZIP.
set -euo pipefail
cd "$(dirname "$0")/.."
s=$1
mkdir -p "$s"/{data,runs,build,audit,sources/neurips}
cp paper.pdf README.md LICENSE Makefile requirements.txt "$s/"
cp -r paper results "$s/"
mkdir -p "$s/scripts"
cp scripts/{*.py,*.sh} "$s/scripts/"
cp data/{SHA256SUMS,parse.json} "$s/data/"
cp sources/neurips/{neurips_2026.tex,neurips_2026.sty,checklist.tex} "$s/sources/neurips/"
cp sources/open-data-card.md "$s/sources/"
cp build/paper.{aux,log,bbl} "$s/build/"
cp runs/{production.log,template.log,prepare.log,prepare.retry.log,prepare.r2.log,smoke.log,verification.log,provenance.json,expected.json,terminal.csv,membership.csv,roles.csv,access.csv,catalog.csv,design.json,design_support.csv,metadata.json,loss.csv.gz,eligible.csv.gz,atomic.csv.gz,complement.csv.gz,exact.csv,theory.json} "$s/runs/"
cp audit/*.{md,json,csv,log} "$s/audit/"
cp -r audit/checks "$s/audit/"
(cd "$s" && find . -type f ! -name MANIFEST.sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > MANIFEST.sha256)
