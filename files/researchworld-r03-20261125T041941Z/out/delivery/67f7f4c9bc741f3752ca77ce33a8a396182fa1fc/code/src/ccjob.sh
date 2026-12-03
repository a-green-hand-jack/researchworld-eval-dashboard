#!/bin/sh
# usage: src/ccjob.sh <board>   common-cell contrasts (analyze_commoncells.py) -> results/tables/commoncells_<board>.csv
# Runs whose history was subsampled (OLB boards) are re-run with --tag _cc, which records the exact z-scale of each fold (same records as the untagged run).
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
g="results/raw/$1__*__z.preds.npz"
g="results/raw/$1__*__z_cc.preds.npz"
python3 -u src/analyze_commoncells.py --B 2000 --glob "$g" --out results/tables/commoncells_$1.csv > logs/cc_$1.log 2>&1
