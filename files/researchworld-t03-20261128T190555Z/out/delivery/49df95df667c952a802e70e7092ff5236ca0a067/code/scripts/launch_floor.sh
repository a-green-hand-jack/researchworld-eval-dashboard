#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch_floor.sh <note> "<dataset model n_inst R_bg R_re>" ...   (one job runs the listed floors sequentially)
note=$1; shift
cmds=""
for spec in "$@"; do
  set -- $spec; ds=$1; mo=$2; n=$3; rb=$4; rr=$5
  cmds="$cmds python3 -u noise_floor.py --dataset $ds --model $mo --mode bg --n_inst $n --R $rb; python3 -u noise_floor.py --dataset $ds --model $mo --mode retrain --n_inst $n --R $rr;"
done
ht-resource run local-compute --cwd $ROOT/src --note "FLOOR $note" -- bash -c "$cmds" > /dev/null
