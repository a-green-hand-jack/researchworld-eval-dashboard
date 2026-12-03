#!/bin/bash
# Copy the code and the cell-level tables into a clone of the delivery repository (paper-repo, branch dev).
# usage: scripts/export_delivery.sh /path/to/paper-repo-clone
set -e
D=$1; R=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p $D/code $D/results
rsync -a --delete --exclude __pycache__ $R/src/ $D/code/src/
rsync -a --delete $R/scripts/ $D/code/scripts/
cp $R/requirements.txt $D/code/requirements.txt
cp $R/docs/code_README.md $D/code/README.md
cp $R/docs/analysis_plan.md $D/code/analysis_plan.md
rsync -a --delete $R/results/tables/ $D/results/tables/
[ -f $R/results/MANIFEST.md ] && cp $R/results/MANIFEST.md $D/results/MANIFEST.md || true
