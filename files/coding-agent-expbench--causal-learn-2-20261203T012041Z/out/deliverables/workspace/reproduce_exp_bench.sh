#!/bin/bash
# Reproduces the experiment: causal-learn modular utilities (Pipeline A) vs manual numpy pipelines (B1, B2).
set -e
cd "$(dirname "$0")"
pip install -q numpy scipy scikit-learn "networkx>=3.3" pydot tqdm momentchi2 statsmodels
python exp/run_experiment.py exp/results.json | tee exp/run_log.txt
python exp/summarize.py exp/results.json | tee exp/summary.txt
