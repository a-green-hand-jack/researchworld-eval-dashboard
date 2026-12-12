#!/bin/bash
# Reproduce GES+BIC experiment from repo root.
cd "$(dirname "$0")"
python -c "import numpy, scipy, sklearn, networkx, pandas" 2>/dev/null || pip install numpy scipy scikit-learn networkx pandas pydot matplotlib tqdm
python exp/ges_bic_demo.py | tee exp/results/output.log 2>/dev/null || { mkdir -p exp/results; python exp/ges_bic_demo.py | tee exp/results/output.log; }
