#!/bin/sh
# usage: src/driftdesignjob.sh   -- launch the Aout_drift runs (one ht-resource job per board/split/dose), tau2 doses 0.01, 0.03, 0.1 (z units)
cd "$(dirname "$0")/.."
for tau in 0.01 0.03 0.1; do
  for b in mteb_eng mteb_wide; do
    for sp in temporal window; do
      extra=""; [ $sp = window ] && extra="--win 0.5,0.75"
      ht-resource run local-compute -- sh src/runjob.sh dd_${b}_${sp}_t$tau --board $b --split $sp $extra --out results/raw --transform z --mmax 2000 --selectors Aout_drift --imputers fa,kernel,knn,ens --tau2 $tau --tag _dd$tau --save_preds 0
    done
  done
  ht-resource run local-compute -- sh src/runjob.sh dd_olb_all62_temporal_t$tau --board olb_all62 --split temporal --out results/raw --transform z --mmax 2000 --max_test 300 --selectors Aout_drift --imputers fa,kernel,knn,ens --tau2 $tau --tag _dd$tau --save_preds 0
done
