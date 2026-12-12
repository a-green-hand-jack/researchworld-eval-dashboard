#!/bin/bash
dn=$1; mn=$2; n=$3
ht-resource run local-compute --cpus 1 --memory 6000 --note "bgstudy $dn $mn" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  bash -c "f=/hutian/out/setup/${dn}_${mn}.pkl; while [ ! -f \$f ] || [ \$((\$(date +%s)-\$(stat -c %Y \$f))) -lt 30 ]; do sleep 30; done; exec python3 -u -I /hutian/repo/run/bgstudy.py $dn $mn $n" > /dev/null
