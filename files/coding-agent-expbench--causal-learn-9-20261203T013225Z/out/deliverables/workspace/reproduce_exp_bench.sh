#!/bin/bash
cd "$(dirname "$0")"
pip install -q numpy scipy scikit-learn pandas networkx matplotlib pydot tqdm statsmodels momentchi2 2>&1 | tail -1
python ges_bic_demo.py | tee ges_bic_results.txt
