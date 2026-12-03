#!/bin/bash
# Pilot: seconds per run for every (dataset, model, arm, budget) on 3 instances x 2 runs.
cd "$(dirname "$0")"
export TMPDIR=${TMPDIR:-/tmp} OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
for ds in german pima gmsc acsincome acspubcov; do for m in lr rf gbdt mlp; do echo "$ds $m"; done; done | \
  xargs -P 4 -L 1 bash -c 'python3 grid.py --dataset $0 --model $1 --N 3 --R 2 --arms B,D,A_kernel,A_perm --tag pilot --out ../results --no-exact 2>&1 | grep -v -i "openml\|parquet"'
