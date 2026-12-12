#!/bin/bash
# Submit the main experiment grid as parallel local-compute jobs (one per suite x protocol/condition).
cd "$(dirname "$0")/.."
R="python3 -u code/run_experiment.py"
for s in mteb_eng2 mteb_fra mteb_deu mteb_nld mteb_rus mteb_indic helm_lite oll; do
  ht-resource run local-compute --cpus 1 --memory 4000 --note "fam-$s" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $s --protocol family --tag main > results/logs/$s-family.log 2>&1"
  ht-resource run local-compute --cpus 1 --memory 4000 --note "rnd-$s" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $s --protocol random --tag main > results/logs/$s-random.log 2>&1"
done
ht-resource run local-compute --cpus 1 --memory 6000 --note "fam-mteb_dense" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R mteb_dense --protocol family --kmax 64 --tag main > results/logs/mteb_dense-family.log 2>&1"
ht-resource run local-compute --cpus 1 --memory 4000 --note "tmp-oll" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R oll --protocol temporal --tag main > results/logs/oll-temporal.log 2>&1"
