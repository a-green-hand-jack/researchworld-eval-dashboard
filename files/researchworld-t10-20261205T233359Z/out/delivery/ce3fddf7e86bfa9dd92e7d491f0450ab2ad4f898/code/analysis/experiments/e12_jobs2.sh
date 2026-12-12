#!/bin/bash
# E12 follow-up: forest's pool is 1596 rows (n + N = 2200 does not fit), so it runs at n=200, N=1300; and the mean for acs_income and california_housing
cd "$(dirname "$0")/.."
for t in cube logistic logit; do python3 experiments/e12_sim.py forest $t 200 1300 1000 mean >/dev/null; done
for s in acs_income california_housing; do
  for t in cube logistic; do python3 experiments/e12_sim.py $s $t 200 2000 1000 mean >/dev/null; done
done
echo "HUTIAN_WAKE: e12 follow-up done"
