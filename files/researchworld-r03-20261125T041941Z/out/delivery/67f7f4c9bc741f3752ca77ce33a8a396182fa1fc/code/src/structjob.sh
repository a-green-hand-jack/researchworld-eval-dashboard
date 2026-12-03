#!/bin/sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd /hutian/repo
python3 -u src/analyze_structure.py > logs/an_structure.log 2>&1 && python3 -u src/analyze_structure_null.py >> logs/an_structure.log 2>&1
