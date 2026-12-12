#!/bin/bash
# copy code/, tests/ (as code/tests/) and results/ to the dev branch of paper-repo (/hutian/paper) and push; working material outside these paths stays here
set -e
P=/hutian/paper; R=/hutian/repo
cd $P && git checkout -q dev && git pull -q --rebase origin dev
mkdir -p $P/code $P/results
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' $R/code/ $P/code/
mkdir -p $P/code/tests && rsync -a --delete --exclude '__pycache__' $R/tests/ $P/code/tests/
rsync -a --delete $R/results/ $P/results/
cd $P && git add code results && (git diff --cached --quiet || git commit -qm "${1:-code and results from experiment-repo}

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>") && git push -q origin dev && git log --oneline | head -1
