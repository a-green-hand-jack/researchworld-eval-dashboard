#!/bin/bash
# Sync code/ and results/ into a clone of paper-repo (default /hutian/paper) on dev, commit and push.
# usage: tools/deliver.sh "message"
set -e
P=${PAPER_CLONE:-/hutian/paper}; R=$(cd "$(dirname "$0")/.." && pwd)
cd "$P"; git checkout -q dev; git pull -q --rebase
mkdir -p code
rsync -a --delete --exclude __pycache__ "$R/src/" code/src/
rsync -a --delete "$R/jobs/" code/jobs/
cp "$R/README.md" "$R/requirements.txt" code/
if [ -z "$CODE_ONLY" ]; then
# delivered result tables (small) and raw runs (npz in LFS, with their json meta) for audit and re-analysis
mkdir -p results/tables
rsync -a --delete --include='*.parquet' --include='meta.json' --exclude='*' "$R/results/tables/" results/tables/
for t in main e3 e3m50 e3m200 e4 pilot q2d; do mkdir -p results/raw/$t; rsync -a --delete --exclude='*.log' "$R/results/$t/" results/raw/$t/; done
printf '*.npz filter=lfs diff=lfs merge=lfs -text\n' > results/.gitattributes
fi
git add -A code; [ -z "$CODE_ONLY" ] && git add -A results || true
git commit -q -m "${1:-experiment-repo: code and results}

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || echo "nothing to commit"
git push -q origin dev
