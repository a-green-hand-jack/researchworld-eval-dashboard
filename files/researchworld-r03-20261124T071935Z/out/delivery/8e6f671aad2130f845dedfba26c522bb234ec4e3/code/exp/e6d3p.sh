#!/bin/bash
# E6d3 family folds, greedyA+FA only, re-run with the pooled test RMSE (test_rmse_pool = sqrt(mean e^2) over held-out models x targets; same seeds/splits as exp/e6d3.sh, d3_rmse reproduces results/E6d3).
# usage: exp/e6d3p.sh SETTING
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
s=$1
for r in 0 1 2 3 4; do
  [ -f results/E6d3p/$s/e6_${s}_rep$r.parquet ] && continue
  case $s in
    OLMB40) python3 -I exp/e6_shift.py $s results/E6d3p/$s --rep $r --max_models 1500 --kgrid 1,2,3,5,8,12,20,30 --family_greedyA;;
    OLMB6) python3 -I exp/e6_shift.py $s results/E6d3p/$s --rep $r --max_models 1500 --kgrid 1,2,3,4,5 --family_greedyA;;
    *) python3 -I exp/e6_shift.py $s results/E6d3p/$s --rep $r --family_greedyA;;
  esac
done
echo "HUTIAN_WAKE: e6d3p $s finished"
