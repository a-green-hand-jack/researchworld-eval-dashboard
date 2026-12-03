#!/bin/sh
# usage: src/rhojob.sh   -> results/tables/rho_rank.csv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
python3 -u src/analyze_rho.py > logs/analyze_rho.log 2>&1
