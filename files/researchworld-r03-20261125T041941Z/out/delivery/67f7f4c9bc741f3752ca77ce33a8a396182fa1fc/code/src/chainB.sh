#!/bin/sh
# protocol stopping rules (alpha 0.1 / 0.2 / 0.3)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
set -e
for a in 0.1 0.2 0.3; do python3 -u src/analyze_stopping.py --alpha $a; done
