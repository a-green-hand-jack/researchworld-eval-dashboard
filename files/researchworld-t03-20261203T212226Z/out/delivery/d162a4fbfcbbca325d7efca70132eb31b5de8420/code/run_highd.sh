#!/bin/bash
# usage: bash run_highd.sh MODEL I0 I1  (one job; single-threaded BLAS)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -u stage_highd.py "$@"
