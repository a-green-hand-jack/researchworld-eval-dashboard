#!/bin/bash
# Reproduce: modular causal-learn graph utilities vs manual numpy pipeline.
set -e
cd "$(dirname "$0")"
python -c "import numpy, scipy, networkx, pandas, matplotlib, pydot, tqdm, statsmodels, sklearn" 2>/dev/null || pip install numpy scipy networkx pandas matplotlib pydot tqdm statsmodels scikit-learn
python exp_bench/run_exp.py 5 exp_bench/results.json | tee exp_bench/run_log.txt
python exp_bench/summarize.py exp_bench/results.json | tee exp_bench/summary.txt
