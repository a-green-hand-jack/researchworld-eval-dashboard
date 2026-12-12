#!/bin/bash
# E6 re-run with the post-hoc d3 column (same seeds/splits as exp/e6.sh; pred_rmse reproduces results/E6). usage: exp/e6d3.sh SETTING
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
s=$1
for r in 0 1 2 3 4; do
  [ -f results/E6d3/$s/e6_${s}_rep$r.parquet ] && continue
  case $s in
    OLMB40) python3 -I exp/e6_shift.py $s results/E6d3/$s --rep $r --max_models 1500 --kgrid 1,2,3,5,8,12,20,30;;
    OLMB6) python3 -I exp/e6_shift.py $s results/E6d3/$s --rep $r --max_models 1500 --kgrid 1,2,3,4,5;;
    *) python3 -I exp/e6_shift.py $s results/E6d3/$s --rep $r;;
  esac
done
echo "HUTIAN_WAKE: e6d3 $s finished"
