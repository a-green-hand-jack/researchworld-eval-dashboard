#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch.sh <dataset> <model> <mseed> <n_inst> <R> <extra run_cell args...>
# One job per cell: reference first, then the shap-library arms and our own arms in parallel (2 CPUs).
ds=$1; mo=$2; ms=$3; n=$4; R=$5; shift 5
EXTRA="$@"
tag=$(echo "$EXTRA" | grep -o -- '--tag [^ ]*' | cut -d' ' -f2)
log=$ROOT/results/logs/${ds}_${mo}_s${ms}${tag}
ht-resource run local-compute --cwd $ROOT/src --note "$ds $mo s$ms n$n R$R $EXTRA" -- bash -c "
python3 -u run_cell.py --dataset $ds --model $mo --mseed $ms --n_inst $n --R $R --arms none $EXTRA > $log.ref.log 2>&1
python3 -u run_cell.py --dataset $ds --model $mo --mseed $ms --n_inst $n --R $R --arms \${ARMS_A:-shapK,shapKdef,shapP} $EXTRA > $log.A.log 2>&1 &
python3 -u run_cell.py --dataset $ds --model $mo --mseed $ms --n_inst $n --R $R --arms \${ARMS_B:-covK,lev,unb} $EXTRA > $log.B.log 2>&1 &
wait"
