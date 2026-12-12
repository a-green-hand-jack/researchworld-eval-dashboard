#!/bin/bash
# Fixed-target protocol (headline comparison): every suite with seed 0 (tag ft30) and the seven small suites with seeds 1, 2 (tags ft30s1, ft30s2).
cd "$(dirname "$0")/.."
R="python3 -u code/run_experiment.py"
job() { n=$1; l=$2; shift 2
  ht-resource run local-compute --cpus 1 --memory 6000 --note "$n" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $* > results/logs/$l.log 2>&1" > /dev/null; }
for s in mteb_eng2 mteb_fra mteb_deu mteb_nld mteb_rus mteb_indic helm_lite oll; do
  job "ft-$s" "$s-fixedtarget" $s --protocol family --target-frac 0.3 --tag ft30
done
job "ft-mteb_dense" "mteb_dense-fixedtarget" mteb_dense --protocol family --target-frac 0.3 --kmax 64 --tag ft30
for seed in 1 2; do
  for s in mteb_eng2 mteb_fra mteb_deu mteb_nld mteb_rus mteb_indic helm_lite; do
    job "ft-s$seed-$s" "$s-fixedtarget-s$seed" $s --protocol family --target-frac 0.3 --seed $seed --tag ft30s$seed
  done
done
