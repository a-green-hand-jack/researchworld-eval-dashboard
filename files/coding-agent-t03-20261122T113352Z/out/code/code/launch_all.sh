#!/bin/bash
# Runs all experiment phases sequentially in priority order (resumable). 4 workers = effective CPU quota of this host.
cd /work
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for ph in ref core default bg refit; do
  .venv/bin/python -I code/run_grid.py $ph --workers 4 >> results/logs/run_$ph.log 2>&1
done
echo ALLDONE >> results/logs/run_refit.log
