#!/bin/bash
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
N=${1:-50}
printf "%s\n" mmlu_pro bbh | xargs -P 2 -I{} bash -c "python3 -u scripts/tune_inner.py --bench {} --n $N >> logs/tune_{}_n$N.log 2>&1"
