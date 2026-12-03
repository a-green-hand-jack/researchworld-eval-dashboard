#!/bin/sh
# usage: src/runjob.sh <log-name> <run_experiment args...>   (single-threaded BLAS so jobs do not oversubscribe)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
log=$1; shift
exec python3 src/run_experiment.py "$@" > logs/$log.log 2>&1
