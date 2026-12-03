#!/bin/sh
# stopping under shift, needed-k, compact stopping table, window confirmation
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
set -e
for a in 0.1 0.2 0.3; do python3 -u src/analyze_stopping_shift.py --alpha $a --B 300 --tag _a$(python3 -c "print(int($a*100))"); done
python3 -u src/summarize_stopping_shift.py
python3 -u src/analyze_needed_k.py --B 1000
