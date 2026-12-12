#!/bin/bash
# Copy code and result files into a clone of paper-repo (dev) and push. Usage: 99_deliver.sh <paper-clone-dir> "<message>"
set -e
P=$1; MSG=$2; R=/hutian/repo
cd $P; git pull -q --rebase origin dev
mkdir -p code results
rsync -a --delete --exclude __pycache__ --exclude 99_deliver.sh $R/src $R/scripts $R/requirements.txt code/
# anonymous, relocatable default paths in the delivered copy
sed -i 's#/hutian/data#./data#; s#/hutian/artifacts#./artifacts#' code/src/*.py code/scripts/*.py
cp $R/README.md README.md
git lfs track 'results/**/*.csv' 'results/**/*.npz' 'results/**/*.parquet' >/dev/null
for f in COLUMNS.md; do cp $R/results/$f results/; done
for f in instance_metrics.csv cell_metrics.csv verdicts.csv validation.csv validation_long.csv cost.csv datasets.csv attribute_names.csv diagnostic_rows.csv diagnostic_summary.csv stopping.csv runs.parquet reference.parquet yardstick_summary.csv yardstick_ratio.csv budget_to_criterion.csv sweep_cells.csv nearTie_cells.csv; do [ -f $R/results/$f ] && cp $R/results/$f results/ || true; done
rsync -a $R/results/treeshap results/ 2>/dev/null || true
rsync -a $R/results/yardstick results/ 2>/dev/null || true
git add -A .gitattributes code results README.md
git commit -qm "$MSG" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" || { echo nothing; exit 0; }
git push -q origin HEAD:dev
