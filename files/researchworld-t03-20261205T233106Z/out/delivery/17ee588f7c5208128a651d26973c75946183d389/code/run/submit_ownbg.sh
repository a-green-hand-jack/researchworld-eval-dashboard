#!/bin/bash
# usage: submit_ownbg.sh DATASET MODEL EXPLAINER [N_INST=100]
dn=$1; mn=$2; ex=$3; n=${4:-100}
ht-resource run local-compute --cpus 1 --memory 4000 --note "ownbg $dn $mn $ex" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  python3 -u -I /hutian/repo/run/ownbg.py $dn $mn $ex $n > /dev/null
