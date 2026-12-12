#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch_ref.sh <dataset> <model> <mseed> <n_inst> <perms|0> [--tag T]
ds=$1; mo=$2; ms=$3; n=$4; P=$5; shift 5
ht-resource run local-compute --cwd $ROOT/src --note "REF $ds $mo s$ms n$n perms$P $*" -- bash -c "python3 -u make_ref.py --dataset $ds --model $mo --mseed $ms --n_inst $n --perms $P $* > $ROOT/results/logs/REF_${ds}_${mo}_s${ms}.log 2>&1"
