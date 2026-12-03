#!/bin/bash
ROOT=$(cd "$(dirname "$0")/.." && pwd); mkdir -p $ROOT/results/logs
# usage: launch_dcurve.sh <dataset@d> <model> <n_inst> <R> <ref_perms>
# Dimension-curve cell (e.g. arrhythmia@40): provisional reference (TreeSHAP / 10 permutations), converged reference
# (2 x ref_perms antithetic permutations, make_ref.py), then the arms in 2 processes. Budgets {1/16, 1/4, 1} x m_default.
ds=$1; mo=$2; n=$3; R=$4; P=$5
log=$ROOT/results/logs/${ds}_${mo}_s0
ht-resource run local-compute --cwd $ROOT/src --note "DCURVE $ds $mo n$n R$R refperms$P" -- bash -c "
python3 -u run_cell.py --dataset $ds --model $mo --mseed 0 --n_inst $n --R $R --arms none --ref_perms 10 > $log.ref.log 2>&1
python3 -u make_ref.py --dataset $ds --model $mo --mseed 0 --n_inst $n --perms $P > $log.REF.log 2>&1
python3 -u run_cell.py --dataset $ds --model $mo --mseed 0 --n_inst $n --R $R --arms shapK,shapKdef,shapP --maxbudget 1 > $log.A.log 2>&1 &
python3 -u run_cell.py --dataset $ds --model $mo --mseed 0 --n_inst $n --R $R --arms covK --maxbudget 1 > $log.B.log 2>&1 &
wait"
