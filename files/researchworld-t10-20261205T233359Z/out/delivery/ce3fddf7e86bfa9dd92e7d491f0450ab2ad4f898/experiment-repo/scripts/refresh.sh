#!/bin/bash
# rebuild the tidy result files from the cells finished so far, push them to experiment-repo main and to paper-repo dev
set -e
R=$(cd "$(dirname "$0")/.." && pwd); PR=${PR:-/hutian/pr/paper-repo}
cd $R
python3 experiments/make_results.py 2>&1 | tail -1
python3 experiments/make_floor.py
python3 experiments/make_ablKB.py
python3 experiments/make_se_calibration.py
python3 experiments/make_matched.py >/dev/null
git lfs install --local >/dev/null  # the big result tables are LFS objects (.gitattributes)
git add -A; git commit -qm "Results refresh: $(ls results/cells/*.npz | wc -l) cell chunks

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || true
git push -q origin main
cd $PR; git lfs install --local >/dev/null; git pull -q --rebase origin dev
$R/scripts/sync_delivery.sh $PR
git add code results
git -c user.name=experiment-repo commit -qm "analysis: results refresh ($(ls $R/results/cells/*.npz | wc -l) cell chunks)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || true
git push -q origin HEAD:dev
git lfs push --all origin >/dev/null 2>&1 || true
