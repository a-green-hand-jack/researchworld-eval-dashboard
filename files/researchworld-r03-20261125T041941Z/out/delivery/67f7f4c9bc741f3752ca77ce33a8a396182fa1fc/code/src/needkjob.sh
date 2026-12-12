#!/bin/sh
# usage: src/needkjob.sh   -> results/tables/needed_k.csv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
python3 -u src/analyze_needed_k.py --B 1000 > logs/needed_k.log 2>&1
