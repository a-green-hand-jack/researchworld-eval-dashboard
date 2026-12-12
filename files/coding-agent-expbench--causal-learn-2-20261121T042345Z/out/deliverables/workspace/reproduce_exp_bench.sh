#!/bin/bash
# Reproduces the modular (causal-learn utilities) vs manual (numpy) pipeline benchmark.
set -e
cd "$(dirname "$0")"
pip install -q numpy scipy networkx pandas tqdm matplotlib pydot graphviz 2>&1 | tail -1 || true
export PYTHONPATH="$PWD:$PYTHONPATH"
python bench_modular_vs_manual.py bench_results.json "${DATA_DIR:-/data/causal}" | tee bench_log.txt
