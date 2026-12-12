#!/bin/bash
# review round 1 follow-up (review): non-additivity measure per instance, and an additive control (German LR on its logit) for kernel vs unbiased
cd "$(dirname "$0")/.."
for c in "german lr_logit" "german lr" "german gbdt_logit" "german rf" "acspc gbdt_logit" "acspc lr_logit" "acspc rf"; do
  set -- $c; ./runpy.sh src/nonadditivity.py --dataset $1 --model $2 --mseed 0 --n 40 --M 2000 --procs 2 >> logs/nonadd.log 2>&1
done
./run.sh --dataset german --model lr_logit --mseed 0 --n 40 --R 20 --explainers kernel,unbiased --budgets 160,2088 --tag addctl > logs/addctl.log 2>&1
echo "HUTIAN_WAKE: chainL done"
