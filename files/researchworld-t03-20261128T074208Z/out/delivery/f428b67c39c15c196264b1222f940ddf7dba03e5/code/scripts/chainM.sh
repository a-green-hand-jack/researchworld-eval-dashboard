#!/bin/bash
# kernel baseline on the acsemp E5 models (gbdt_logit, lr_logit; 40 instances, same instances/model seed as chain J's E5 and E4): equal-cost comparison with the certificates
cd "$(dirname "$0")/.."
for m in lr_logit gbdt_logit; do
  ./run.sh --dataset acsemp --model $m --mseed 0 --n 40 --R 20 --explainers kernel --budgets 128,520,2080,8320 --tag e5k > logs/e5k_acsemp_$m.log 2>&1
done
echo "HUTIAN_WAKE: chainM done"
