#!/bin/bash
# usage: submit_val.sh MODE DATASET MODEL [N]   (waits for the cell's setup file)
mode=$1; dn=$2; mn=$3; n=$4
ht-resource run local-compute --cpus 1 --memory 6000 --note "validate $mode $dn $mn" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  bash -c "f=/hutian/out/setup/${dn}_${mn}.pkl; while [ ! -f \$f ] || [ \$((\$(date +%s)-\$(stat -c %Y \$f))) -lt 30 ]; do sleep 30; done; exec python3 -u -I /hutian/repo/run/validate_refs.py $mode $dn $mn $n" > /dev/null
