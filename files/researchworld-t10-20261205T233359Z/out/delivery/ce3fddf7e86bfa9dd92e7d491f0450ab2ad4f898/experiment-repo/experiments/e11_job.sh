#!/bin/bash
# E11 quantile rerun with per-draw output (same seeds as the first run; results/e11_quantile.csv must reproduce)
cd "$(dirname "$0")/.."
E11_PROCS=${E11_PROCS:-3} python3 experiments/e11_quantile.py 500 > results/e11_quantile.log 2>&1
echo "HUTIAN_WAKE: e11 per-draw rerun done"
