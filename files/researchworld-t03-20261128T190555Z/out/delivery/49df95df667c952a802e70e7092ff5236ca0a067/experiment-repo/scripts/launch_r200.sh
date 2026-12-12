#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch_r200.sh <dataset> <model> <n> <R> <arms>   (arms run in parallel processes inside one job)
ds=$1; mo=$2; n=$3; R=$4; arms=$5
cmd=""
for arm in ${arms//,/ }; do cmd="$cmd python3 -u subset_R.py --dataset $ds --model $mo --n $n --R $R --arms $arm > $ROOT/results/logs/r200_${ds}_${mo}_$arm.log 2>&1 &"; done
ht-resource run local-compute --cwd $ROOT/src --note "R200 $ds $mo n$n R$R $arms" -- bash -c "$cmd wait"
