#!/bin/bash
# all payoff tables of one small-d data set (pima, gmsc, acs): 4 models x (main + 4 bootstrap variants)
ds=$1
for m in lr rf xgb mlp; do for v in 0 1 2 3 4; do python -u stage_tables.py $ds $m $v 0 1 | tail -1; done; done
