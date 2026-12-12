#!/bin/bash
cd /work
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
until grep -q ALLDONE results/logs/run_refit.log 2>/dev/null; do sleep 60; done
.venv/bin/python -I code/run_grid.py lev --workers 4 >> results/logs/run_lev.log 2>&1
