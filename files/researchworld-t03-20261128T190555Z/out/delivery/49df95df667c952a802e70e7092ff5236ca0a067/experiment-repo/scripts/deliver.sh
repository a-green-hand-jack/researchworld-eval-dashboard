#!/bin/bash
# usage: deliver.sh <paper-repo clone>   copies the shippable parts of this repository into <clone>/code and <clone>/results
ROOT=$(cd "$(dirname "$0")/.." && pwd); D=$1
rm -rf $D/code $D/results; mkdir -p $D/code $D/results
cp $ROOT/code/README.md $ROOT/code/requirements.txt $D/code/
for p in src analysis scripts; do mkdir -p $D/code/$p; cp $ROOT/$p/*.py $ROOT/$p/*.sh $D/code/$p/ 2>/dev/null; done
cp $ROOT/results/ANALYSIS_PLAN.md $ROOT/results/STATUS.md $D/results/
cp -r $ROOT/results/summary $D/results/summary
for p in raw_floor raw_e5 raw_R200; do [ -d $ROOT/results/$p ] && cp -r $ROOT/results/$p $D/results/$p; done
# per-cell metadata and references (small): enough to see instances, d, AUC and phi*
for c in $ROOT/results/raw/*/; do n=$(basename $c); mkdir -p $D/results/cells/$n; cp $c/meta.json $c/ref.npz $D/results/cells/$n/ 2>/dev/null; done
find $D -name __pycache__ -prune -exec rm -rf {} \;
du -sh $D/code $D/results
