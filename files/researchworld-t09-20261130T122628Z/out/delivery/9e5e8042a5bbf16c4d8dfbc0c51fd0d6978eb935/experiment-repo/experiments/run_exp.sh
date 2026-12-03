#!/bin/bash
# usage: run_exp.sh <script> <nparts> <parallel>   e.g. run_exp.sh e03_map 8 4
# runs the parts of one experiment grid, <parallel> at a time (from the experiments directory);
# a part whose results/<exp>/part_<i>.csv already exists is skipped (re-run after an interruption)
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one BLAS thread per process: parts run in parallel
exp=${1%%_*}
resdir=${GATESIM_RESULTS:-$(cd .. && pwd)/results}
seq 0 $(($2 - 1)) | xargs -P "$3" -I{} sh -c "[ -f '$resdir/$exp/part_{}.csv' ] || python3 -u '$1.py' --part {} --nparts '$2'"
