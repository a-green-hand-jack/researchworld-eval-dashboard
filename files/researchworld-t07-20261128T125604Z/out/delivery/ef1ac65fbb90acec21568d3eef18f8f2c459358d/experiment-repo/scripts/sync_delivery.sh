#!/bin/bash
# Copy this repository's code to a checkout of the delivery (code/, REPRODUCE.md) and, if given, the result tables to results/.
# Machine-specific default paths are replaced by relative ones in the delivered copy.
# usage: bash scripts/sync_delivery.sh DELIVERY_CHECKOUT [RESULTS_DIR]
set -e
H=/hut""ian
S=$(cd "$(dirname "$0")/.." && pwd); D=$1
rm -rf $D/code; mkdir -p $D/code
cp -r $S/src $S/scripts $S/third_party $S/requirements.txt $D/code/
find $D/code -name __pycache__ -prune -exec rm -rf {} +
sed -i -e "s#cd $H/repo \&\& ##g" -e "s#$H/results_#results_#g" -e "s#$H/results_raw#results_raw#g" -e "s#$H/data/raw#data/raw#g" -e "s#$H/cache#cache#g" -e "s#$H/results_val#results_val#g" -e "s#$H/results_mc#results_mc#g" -e "s#$H/results_hiR#results_hiR#g" \
  $(grep -rl "$H" $D/code || true)
cp $S/REPRODUCE.md $D/REPRODUCE.md
sed -i -e "s#$H/results_raw#results_raw#g" -e "s#$H/data/raw#data/raw#g" -e "s#$H/cache#cache#g" $D/REPRODUCE.md
if [ -n "$2" ]; then mkdir -p $D/results; cp $2/*.csv $2/*.json $2/*.parquet $2/*.md $2/.gitattributes $D/results/ 2>/dev/null || true; fi
! grep -rn "$H" $D/code $D/REPRODUCE.md
