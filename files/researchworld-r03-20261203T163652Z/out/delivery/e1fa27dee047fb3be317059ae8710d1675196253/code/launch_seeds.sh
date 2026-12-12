#!/bin/bash
# Third batch: seed robustness of the fixed-target protocol (different fold assignment, target draw, random sets) on the seven small suites.
cd "$(dirname "$0")/.."
R="python3 -u code/run_experiment.py"
for seed in 1 2; do
  for s in mteb_eng2 mteb_fra mteb_deu mteb_nld mteb_rus mteb_indic helm_lite; do
    ht-resource run local-compute --cpus 1 --memory 4000 --note "ft-s$seed-$s" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $s --protocol family --target-frac 0.3 --seed $seed --tag ft30s$seed > results/logs/$s-fixedtarget-s$seed.log 2>&1" > /dev/null
  done
done
