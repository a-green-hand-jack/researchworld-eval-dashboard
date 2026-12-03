#!/bin/sh
# usage: src/shiftjob.sh <alpha>   -> results/tables/stopping_shift_a<alpha*100>.csv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
python3 -u src/analyze_stopping_shift.py --alpha $1 --B 300 --tag _a$(python3 -c "print(int($1*100))") > logs/shift_a$1.log 2>&1
