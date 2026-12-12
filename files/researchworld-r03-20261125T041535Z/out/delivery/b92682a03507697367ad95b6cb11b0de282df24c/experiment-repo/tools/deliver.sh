#!/bin/sh
# Copy code/ and results/ (+ reproduction notes, design record) into the delivery root (paper-repo, branch dev) and push.
set -e
D=/hutian/paper-repo; R=/hutian/repo
cd $D && git fetch -q origin && git checkout -q dev && git reset -q --hard origin/dev
mkdir -p $D/code $D/results
rsync -a --delete --exclude '__pycache__' $R/code/ $D/code/
rsync -a --delete $R/results/ $D/results/
cp $R/README.md $D/code/REPRODUCE.md; cp $R/DESIGN.md $D/code/DESIGN.md
cd $D && git add -A code results && (git diff --cached --quiet || git commit -q -m "$1") && git push -q origin HEAD:dev && echo pushed
