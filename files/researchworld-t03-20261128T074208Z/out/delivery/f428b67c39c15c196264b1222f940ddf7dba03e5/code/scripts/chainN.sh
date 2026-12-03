#!/bin/bash
# kernel_default (shap 0.51.0 library default) on acsemp d=16 at the default budget, paired with kernel (l1_reg=False) in the same cell (review: required in every d>=12 cell; the first acsemp chains did not include it)
cd "$(dirname "$0")/.."
for m in lr gbdt; do
  ./run.sh --dataset acsemp --model $m --mseed 0 --n 100 --R 20 --explainers kernel,kernel_default --budgets 2080 --tag v1kd > logs/v1kd_acsemp_$m.log 2>&1
done
echo "HUTIAN_WAKE: chainN done"
