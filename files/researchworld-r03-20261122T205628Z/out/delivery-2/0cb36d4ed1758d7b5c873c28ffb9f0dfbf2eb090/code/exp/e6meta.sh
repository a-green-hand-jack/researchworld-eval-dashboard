#!/bin/bash
# usage: exp/e6meta.sh  -- fit size and rank of every E6 split (for the fpe stopping rule); also E6 on LIVEBENCH
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
for r in 0 1 2 3 4; do
  for s in A1 A2 HELMMMLU HELMLITE OLMB6; do [ -f results/E6/$s/e6meta_${s}_rep$r.csv ] || python3 -I exp/e6_meta.py $s results/E6/$s --rep $r; done
  [ -f results/E6/OLMB40/e6meta_OLMB40_rep$r.csv ] || python3 -I exp/e6_meta.py OLMB40 results/E6/OLMB40 --rep $r --max_models 1500
done
echo "HUTIAN_WAKE: e6meta finished"
