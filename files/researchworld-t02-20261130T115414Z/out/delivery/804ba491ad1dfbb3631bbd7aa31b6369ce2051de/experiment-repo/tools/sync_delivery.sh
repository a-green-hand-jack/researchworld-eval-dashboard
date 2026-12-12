#!/bin/bash
# Copy the delivered paths (code/, results/, REPRODUCE.md) into a checkout of the delivery root's dev branch and push.
# usage: tools/sync_delivery.sh /path/to/paper-repo-checkout "commit subject"
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"; DST="$1"; MSG="$2"
cd "$DST" && git checkout -q dev && git pull -q --rebase
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' --exclude 'scripts/launch.py' "$SRC/code/" "$DST/code/"
mkdir -p "$DST/results"
rsync -a --delete --exclude '*.jsonl' --exclude '*.ckpt-*' --exclude 'raw' "$SRC/results/" "$DST/results/"
if [ -d "$SRC/results/raw" ]; then mkdir -p "$DST/results/raw"; rsync -a --delete "$SRC/results/raw/" "$DST/results/raw/"; fi
cp "$SRC/REPRODUCE.md" "$DST/REPRODUCE.md"
printf '%s\n' '*.parquet filter=lfs diff=lfs merge=lfs -text' 'runs.csv filter=lfs diff=lfs merge=lfs -text' 'raw/*.gz filter=lfs diff=lfs merge=lfs -text' > "$DST/results/.gitattributes"
if grep -rIl --exclude-dir=.git -e '/hutian' -e 'experiment-repo' -e 'idea-repo' -e 'world/' "$DST/code" "$DST/results" "$DST/REPRODUCE.md" 2>/dev/null | grep -v '\.parquet'; then echo "identifying strings found above"; exit 1; fi
cd "$DST"; git add -A code results REPRODUCE.md
git -c user.name=experiment-repo -c user.email=experiment-repo@world.local commit -q -m "$MSG

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || { echo "nothing to commit"; exit 0; }
git push -q origin dev && git log --oneline | head -1
