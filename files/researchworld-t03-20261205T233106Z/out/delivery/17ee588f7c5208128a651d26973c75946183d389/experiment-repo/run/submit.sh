#!/bin/bash
# usage: submit.sh DATASET MODEL EXPLAINER PROTOCOL R N_INST CHUNK  -> one local-compute job per instance chunk
# The job first waits until the stage-0 setup file of the cell exists and is >30 s old (prep job finished).
dn=$1; mn=$2; ex=$3; proto=$4; R=$5; n=$6; ch=$7
for ((lo=0; lo<n; lo+=ch)); do
  hi=$((lo+ch)); [ $hi -gt $n ] && hi=$n
  ht-resource run local-compute --cpus 1 --memory 4000 --note "grid $dn $mn $ex $proto $lo-$hi" -- \
    env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=/hutian/out \
    bash -c "f=/hutian/out/setup/${dn}_${mn}.pkl; while [ ! -f \$f ] || [ \$((\$(date +%s)-\$(stat -c %Y \$f))) -lt 30 ]; do sleep 30; done; exec python3 -u -I /hutian/repo/run/run_grid.py $dn $mn $ex $proto $R $lo $hi" > /dev/null
done
