#!/bin/bash
# usage: submit_lim.sh DATASET MODEL N_LIM N_RUNS MULT [MEM_MB=6000]   (waits for the cell's setup file like submit.sh)
dn=$1; mn=$2; nl=$3; nr=$4; mult=$5; mem=${6:-6000}
ht-resource run local-compute --cpus 1 --memory $mem --note "philim $dn $mn" -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
  bash -c "f=/hutian/out/setup/${dn}_${mn}.pkl; while [ ! -f \$f ] || [ \$((\$(date +%s)-\$(stat -c %Y \$f))) -lt 30 ]; do sleep 30; done; exec python3 -u -I /hutian/repo/run/philim.py $dn $mn $nl $nr $mult" > /dev/null
