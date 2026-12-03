#!/bin/bash
# Reproduces the modular-vs-manual causal pipeline timing experiment. Run from repo root.
set -e
cd "$(dirname "$0")"
pip install -q numpy scipy scikit-learn graphviz statsmodels pandas matplotlib networkx pydot tqdm momentchi2 2>&1 | tail -1 || true
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD:$PYTHONPATH"
export CAUSAL_DATA_DIR=${CAUSAL_DATA_DIR:-/data/causal}
python exp_modular_vs_manual.py results.json
python summarize.py results.json | tee results_summary.txt
