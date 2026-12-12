#!/bin/bash
# usage: submit_floor.sh DATASET MODEL SEED_LO SEED_HI N_INST  (waits for the cell's setup file like submit.sh)
dn=$1; mn=$2; lo=$3; hi=$4; n=$5
ht-resource run local-compute --cpus 1 --memory 4000 --note "floor $dn $mn seeds $lo-$hi" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  bash -c "f=/hutian/out/setup/${dn}_${mn}.pkl; while [ ! -f \$f ] || [ \$((\$(date +%s)-\$(stat -c %Y \$f))) -lt 30 ]; do sleep 30; done; exec python3 -u -I /hutian/repo/run/seedfloor.py $dn $mn $lo $hi $n" > /dev/null
