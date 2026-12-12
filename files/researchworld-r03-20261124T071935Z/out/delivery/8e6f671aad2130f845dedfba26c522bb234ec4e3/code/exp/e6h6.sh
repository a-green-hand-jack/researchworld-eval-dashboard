#!/bin/bash
# H6 inside the k* rule, family folds of E6 (request idea-review #8, idea #9). usage: exp/e6h6.sh SETTING REP
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
s=$1; r=$2
case $s in
  OLMB40) python3 -I exp/e6_h6.py $s results/E6h6/$s --rep $r --max_models 1500 --kgrid 1,2,3,5,8,12,20,30;;
  OLMB6) python3 -I exp/e6_h6.py $s results/E6h6/$s --rep $r --max_models 1500 --kgrid 1,2,3,4,5;;
  *) python3 -I exp/e6_h6.py $s results/E6h6/$s --rep $r;;
esac
echo "HUTIAN_WAKE: e6h6 $s rep$r finished"
