#!/bin/bash
# Fixed-target-set check (idea-repo#5 item 1, story-repo#6 item 1). usage: exp/e_fixedtarget.sh FIRST LAST
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
F=$1; L=$2; S=${3:-"A1 A2"}
G=greedyA,greedyAT,greedyAcomp,greedyGauss,central,pivqr,leverage,fwdreg
for s in $S; do
  K=1,2,3,5,8,12,20,30,45,60; [ $s = A2 ] && K=1,2,3,5,8,12
  for r in $(seq $F $L); do
    [ -f results/${s}_fixT/rec_rep$r.parquet ] || python3 -I exp/run_cv.py --setting $s --rep $r --out results/${s}_fixT --target_frac 0.5 --selectors $G --methods mean,fa,gcov,ridge --kgrid $K --n_random 100 --n_random_decision 5
  done
done
echo "HUTIAN_WAKE: fixedtarget $S $F-$L finished"
