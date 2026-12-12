#!/bin/bash
# H3'' hybrid + split conformal.  usage: exp/e_h3conf.sh SETTING  (reps 0-4)
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
for r in 0 1 2 3 4; do
  [ -f results/H3conf/$1/h3conf_$1_rep$r.parquet ] || python3 -I exp/e_h3conf.py $1 results/H3conf/$1 --rep $r
done
echo "HUTIAN_WAKE: h3conf $1 finished"
