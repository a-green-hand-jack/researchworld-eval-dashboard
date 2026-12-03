#!/bin/sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
python3 -u src/analyze_decision.py --glob "results/raw/*__z.preds.npz"
