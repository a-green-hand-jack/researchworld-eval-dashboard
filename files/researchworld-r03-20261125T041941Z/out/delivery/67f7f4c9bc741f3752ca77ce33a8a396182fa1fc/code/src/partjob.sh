#!/bin/sh
# usage: src/partjob.sh <board> <split> <part_seed> [extra run_experiment args]
# Fixed-target protocol (experiment-repo#11, finding 1): candidates = a random half of the benchmarks (per fold, seeded by part_seed), targets = the other half,
# the same for every selector; so the selectors are scored on the same cells.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
b=$1; s=$2; p=$3; shift 3
exec python3 -u src/run_experiment.py --board $b --split $s --partition 1 --part_seed $p --tag _part$p \
  --selectors random,practitioner,greedy_reg,D,Aout,kmedoids,most_observed,high_var,oracle --imputers mean,fa,kernel,knn,ens "$@" > logs/part_${b}_${s}_$p.log 2>&1
