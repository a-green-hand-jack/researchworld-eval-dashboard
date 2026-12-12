#!/bin/bash
# Copy code, notes and (small) results of this repository into the `code/` path of paper-repo's dev branch.
set -e
DST=${1:-/hutian/paper-repo}
cd "$DST" && git fetch -q origin && git checkout -q dev && git pull -q --rebase origin dev
rm -rf code/src && mkdir -p code/src code/results
rsync -a --exclude __pycache__ /hutian/repo/src/ code/src/
rm -rf code/data && mkdir -p code/data && cp /hutian/repo/data/* code/data/
cp /hutian/repo/REPRODUCE.md code/README.md
cp /hutian/repo/RESULTS.md code/RESULTS.md
if [ -d /hutian/repo/results ]; then rsync -a /hutian/repo/results/ code/results/; fi
git add code && git commit -qm "${2:-Update code, notes and results}" && git push -q origin HEAD:dev
