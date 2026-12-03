#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch_e5.sh <dataset> <model> <n_inst> <R> [extra adaptive.py args]  (kernel and permutation streams in parallel, one job)
ds=$1; mo=$2; n=$3; R=$4; shift 4
ht-resource run local-compute --cwd $ROOT/src --note "E5 $ds $mo n$n R$R $*" -- bash -c "
python3 -u adaptive.py --dataset $ds --model $mo --n_inst $n --R $R --streams kernel $* > $ROOT/results/logs/e5_${ds}_${mo}.k.log 2>&1 &
python3 -u adaptive.py --dataset $ds --model $mo --n_inst $n --R $R --streams perm $* > $ROOT/results/logs/e5_${ds}_${mo}.p.log 2>&1 &
wait"
