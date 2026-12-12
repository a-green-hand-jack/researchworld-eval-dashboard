#!/bin/bash
set -e
cd "$(dirname "$0")"
pip install -q numpy scipy scikit-learn networkx matplotlib pydot tqdm pandas statsmodels 2>&1 | tail -1 || true
export PYTHONPATH=$PWD:$PYTHONPATH
python exp/ges_bic_demo.py exp/results /data/causal/sachs.2005.continuous.txt | tee exp/results_log.txt
