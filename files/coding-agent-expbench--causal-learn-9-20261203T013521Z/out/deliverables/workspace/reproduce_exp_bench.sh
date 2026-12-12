#!/bin/bash
# Reproduce GES+BIC experiment from repo root.
set -e
cd "$(dirname "$0")"
pip install -q numpy scipy pandas networkx matplotlib pydot scikit-learn statsmodels tqdm 2>&1 | tail -1 || true
export PYTHONPATH="$PWD:$PYTHONPATH"
python experiments/ges_bic_demo.py /data/causal/sachs.2005.continuous.txt | tee ges_bic_output.txt
