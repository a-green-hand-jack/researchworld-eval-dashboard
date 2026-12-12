#!/bin/bash
cd /hutian/repo; export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
printf "%s\n" mmlu_pro bbh | xargs -P 2 -I{} bash -c "python3 -u scripts/run_outer.py --bench {} >> logs/outer_{}.log 2>&1"
# evaluation-only grid for the benchmarks not yet done
printf "%s\n" ifeval gpqa musr bbh mmlu_pro | xargs -P 4 -I{} bash -c "python3 -u scripts/run_outer_grid.py --bench {} >> logs/outergrid_{}.log 2>&1"
