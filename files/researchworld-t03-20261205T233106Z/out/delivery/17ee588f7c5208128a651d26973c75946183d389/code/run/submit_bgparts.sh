#!/bin/bash
# usage: submit_bgparts.sh DATASET MODEL N_INST  -- the background study of one cell as parallel parts (German MLP: one 4-hour job is too close to the job limit)
dn=$1; mn=$2; n=$3
sub() { ht-resource run local-compute --cpus 1 --memory 3000 --note "bgpart $dn $mn K$1 $2-$3" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  python3 -u -I /hutian/repo/run/bgstudy.py $dn $mn $n $1 $2 $3 > /dev/null; }
sub 10 0 20; sub 50 0 20
for K in 100; do for j in 0 10; do sub $K $j $((j+10)); done; done
for j in 0 2 4 6 8 10 12 14 16 18; do sub 500 $j $((j+2)); done
