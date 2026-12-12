#!/bin/sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd /hutian/repo; mkdir -p /hutian/results_raw/diag
exec python3 -u -I scripts/20_diagnostic_vr.py "$1" /hutian/results_raw/diag/"$1".csv
