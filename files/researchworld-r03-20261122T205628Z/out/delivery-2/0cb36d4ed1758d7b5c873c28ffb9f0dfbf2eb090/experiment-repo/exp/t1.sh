#!/bin/bash
# usage: exp/t1.sh SETTING  -- T1 split-history forecast (5 reps x 5 folds x 4 splits)
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
python3 -I exp/e_t1.py $1 results/T1 --reps 5 --nsplit 4 > results/T1/log_$1.txt 2>&1
echo "HUTIAN_WAKE: t1 $1 finished"
