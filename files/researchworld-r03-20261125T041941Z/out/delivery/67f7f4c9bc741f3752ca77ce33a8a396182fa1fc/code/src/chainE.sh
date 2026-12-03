#!/bin/sh
# target-set controls over every board: partition protocol, common-cell tables -> target_confound
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
set -e
python3 -u src/analyze_partition.py --B 2000
python3 -u src/summarize_target_confound.py
