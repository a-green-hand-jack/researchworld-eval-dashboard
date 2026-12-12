#!/bin/bash
# Second batch: fixed-target protocol on every suite, and data-condition sweeps (history size M, missingness) on MTEB(eng,v2) and the dense MTEB block.
cd "$(dirname "$0")/.."
R="python3 -u code/run_experiment.py"
job() { # note, log, args...
  n=$1; l=$2; shift 2
  ht-resource run local-compute --cpus 1 --memory 6000 --note "$n" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $* > results/logs/$l.log 2>&1" > /dev/null
}
for s in mteb_eng2 mteb_fra mteb_deu mteb_nld mteb_rus mteb_indic helm_lite oll; do
  job "ft-$s" "$s-fixedtarget" $s --protocol family --target-frac 0.3 --tag ft30
done
job "ft-mteb_dense" "mteb_dense-fixedtarget" mteb_dense --protocol family --target-frac 0.3 --kmax 64 --tag ft30
for m in 20 40 60; do job "m$m-eng2" "mteb_eng2-m$m" mteb_eng2 --protocol family --train-m $m --tag m$m; done
for q in 0.2 0.4 0.6; do job "q$q-eng2" "mteb_eng2-q$q" mteb_eng2 --protocol family --miss-q $q --tag q$q; done
for m in 30 60 100; do job "m$m-dense" "mteb_dense-m$m" mteb_dense --protocol family --kmax 64 --train-m $m --tag m$m; done
for q in 0.2 0.4 0.6; do job "q$q-dense" "mteb_dense-q$q" mteb_dense --protocol family --kmax 64 --miss-q $q --tag q$q; done
