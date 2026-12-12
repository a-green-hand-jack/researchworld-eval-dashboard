#!/bin/sh
# Sync code/ and results/ into a clone of paper-repo (dev) at $1 and push. results/*.csv|npz|log go through Git LFS.
set -e
P=$1
cd "$P" && git checkout -q dev && git pull -q --rebase origin dev
cd - >/dev/null
rm -rf "$P/code" && mkdir -p "$P/code" "$P/results"
cp -r gatelib experiments README.md requirements.txt data "$P/code/"
printf '*.npz filter=lfs diff=lfs merge=lfs -text\n*.csv filter=lfs diff=lfs merge=lfs -text\n' > "$P/results/.gitattributes"
printf '*.zip filter=lfs diff=lfs merge=lfs -text\n*.gz filter=lfs diff=lfs merge=lfs -text\n' > "$P/code/data/.gitattributes"
rsync -a --delete --exclude .gitattributes results/ "$P/results/"
find "$P/code" -name __pycache__ -prune -exec rm -rf {} \;
cd "$P" && git add -A code results && git commit -qm "$2" && git pull -q --rebase origin dev && git push -q origin dev
git log --oneline | head -2
