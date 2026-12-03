#!/bin/bash
set -e
cd "$(dirname "$0")"
python -c "import causallearn" 2>/dev/null || pip install -e . || pip install numpy scipy scikit-learn networkx pandas pydot tqdm statsmodels
python ges_bic_demo.py | tee ges_bic_results.txt
