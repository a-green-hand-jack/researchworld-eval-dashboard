#!/bin/sh
# usage: scripts/job_sens.sh <tag in d1|d4|inneriid> <benchmark>; secondary sensitivity run, results to /hutian/results_raw/sens_<tag>
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$(dirname "$0")/.."
exec python3 -u -I scripts/run_split.py "$2" /hutian/results_raw/sens_"$1" --config sens_"$1".json --regimes iid,frontier,family
