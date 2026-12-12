#!/bin/bash
# usage: exp/e6_lb.sh -- E6 on LIVEBENCH (not in the first E6 run), reps 0-4
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
for r in 0 1 2 3 4; do
  [ -f results/E6/LIVEBENCH/e6_LIVEBENCH_rep$r.parquet ] || python3 -I exp/e6_shift.py LIVEBENCH results/E6/LIVEBENCH --rep $r
  [ -f results/E6/LIVEBENCH/e6meta_LIVEBENCH_rep$r.csv ] || python3 -I exp/e6_meta.py LIVEBENCH results/E6/LIVEBENCH --rep $r
done
echo "HUTIAN_WAKE: e6 LIVEBENCH finished"
