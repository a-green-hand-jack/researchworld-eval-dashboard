#!/bin/bash
# review round 1 (review must 3, 6): R=200 reruns on 30 instances, kernel only, a mid and the default budget (tag v200)
cd "$(dirname "$0")/.."
./runpy.sh src/make_refs.py --dataset german --model lr --mseed 0 --n 30 --method exact_lr --tag v200
./run.sh --dataset german --model gbdt_logit --mseed 0 --n 30 --R 200 --explainers kernel --budgets 160,2088 --tag v200
./run.sh --dataset german --model lr --mseed 0 --n 30 --R 200 --explainers kernel --budgets 160,2088 --tag v200 || true
./run.sh --dataset acsemp --model lr --mseed 0 --n 30 --R 200 --explainers kernel --budgets 128,2080 --tag v200
./run.sh --dataset acsemp --model gbdt --mseed 0 --n 30 --R 200 --explainers kernel --budgets 128,2080 --tag v200
echo "HUTIAN_WAKE: chainK done"
