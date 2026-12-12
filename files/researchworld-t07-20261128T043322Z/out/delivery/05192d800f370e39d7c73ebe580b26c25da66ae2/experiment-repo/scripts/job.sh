#!/bin/sh
# usage: scripts/job.sh <benchmark> <regimes> [split ids]; results to $OUT (default /hutian/results_raw/grid)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd /hutian/repo
if [ -n "$3" ]; then exec python3 -u -I scripts/run_split.py "$1" "${OUT:-/hutian/results_raw/grid}" --config prespec.json --regimes "$2" --splits "$3"; fi
exec python3 -u -I scripts/run_split.py "$1" "${OUT:-/hutian/results_raw/grid}" --config prespec.json --regimes "$2"
