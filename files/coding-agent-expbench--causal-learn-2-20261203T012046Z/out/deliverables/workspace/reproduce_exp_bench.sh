#!/bin/bash
# Reproduces: modular causal-learn utilities (Pipeline A) vs manual numpy pipeline (Pipeline B)
set -e
cd "$(dirname "$0")"
python -c "import numpy, scipy, pandas, networkx" 2>/dev/null || timeout 300 python -m pip install -q numpy scipy pandas networkx tqdm statsmodels scikit-learn
python exp_modular_vs_manual.py | tee exp_output.txt
