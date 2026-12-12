#!/bin/bash
# Reproduce: causal-learn modular pipeline vs manually assembled pipelines (time + agreement of results)
set -e
cd "$(dirname "$0")"
mkdir -p exp_bench/results
pip install -q numpy scipy scikit-learn networkx pandas matplotlib tqdm graphviz pydot statsmodels momentchi2 >/dev/null 2>&1 || true
export CAUSAL_DATA_DIR=${CAUSAL_DATA_DIR:-/data/causal}
python exp_bench/run_experiment.py | tee exp_bench/results/log.txt
python exp_bench/analyze.py | tee exp_bench/results/summary.txt
