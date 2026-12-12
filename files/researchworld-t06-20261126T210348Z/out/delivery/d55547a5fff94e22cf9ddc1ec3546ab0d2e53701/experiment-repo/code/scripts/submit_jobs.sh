#!/bin/bash
# submit every line of jobs.txt (or those matching $1) to the world's compute resource
cd "$(dirname "$0")"
grep -v '^#' jobs.txt | grep -E "${1:-.}" | while IFS='|' read cpus note cmd; do
  ht-resource run local-compute --cpus "$cpus" --cwd "$PWD" --note "$note" -- \
    env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -I -u $cmd | grep '"ref"'
done
