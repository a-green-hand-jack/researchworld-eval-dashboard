#!/bin/bash
# stage 2 for one data set: exact vectors, then all estimators for all models
ds=$1
ests="kernel perm leverage"
if [ "$ds" = "german" ]; then ests="kernel perm leverage kernel_l1"; fi
for m in lr rf xgb mlp; do
  python -u stage_exact.py $ds $m | tail -1
  for e in $ests; do python -u stage_est.py $ds $m $e | tail -1; done
done
