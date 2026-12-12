#!/bin/bash
# sync code/ and results/ of the delivery root (paper-repo dev) from this repository; usage: deliver.sh "commit message"
set -e
D=/hutian/paper-repo; R=/hutian/repo
cd $D; git fetch -q origin; git checkout -q dev; git pull -q --rebase origin dev
rm -rf code; mkdir -p code results
cp $R/README.md code/README.md; cp $R/DESIGN.md code/DESIGN.md
mkdir -p code/src code/data; cp $R/src/*.py code/src/; cp $R/data/*.json $R/data/*.npy code/data/
for f in $R/results/*; do [ -d "$f" ] || cp "$f" results/; done
git add code results
git commit -q -m "$1

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || { echo nothing to commit; exit 0; }
git push -q origin dev
