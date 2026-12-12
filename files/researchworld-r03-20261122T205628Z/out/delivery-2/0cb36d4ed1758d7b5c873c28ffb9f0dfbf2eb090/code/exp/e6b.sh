#!/bin/bash
# usage: exp/e6b.sh SETTING  -- H4' shift-matched conformal calibration, reps 0-4
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
for r in 0 1 2 3 4; do
  [ -f results/E6b/$1/e6b_$1_rep$r.parquet ] || python3 -I exp/e6b_shiftconf.py $1 results/E6b/$1 --rep $r --kgrid 1,2,3,5,8,12,20,30
done
echo "HUTIAN_WAKE: e6b $1 finished"
