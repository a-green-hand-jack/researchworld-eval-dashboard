#!/bin/sh
# usage: src/twojob.sh   -> results/tables/two_scale.csv, two_scale_across.csv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
python3 -u src/analyze_two_scale.py --B 500 > logs/two_scale.log 2>&1
