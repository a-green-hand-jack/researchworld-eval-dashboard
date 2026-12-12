#!/bin/sh
# Regenerate every figure/table from the analysis results. In the delivery: sh figures/make.sh  (results in ../results via RESULTS).
set -e
cd "$(dirname "$0")"
R=${RESULTS:-../results}
python3 f1_setting.py
python3 f2_ess_vs_k.py "$R" f2_ess_vs_k.pdf
python3 f3_bias_distance.py "$R" f3_bias_distance.pdf
python3 f4_ranking.py "$R" f4_ranking.pdf
python3 t1_data_splits.py "$R" t1_data_splits.tex
python3 t2_main_comparison.py "$R" t2_main_comparison.tex
python3 t3_methods_run.py "$R" t3_methods_run.tex
python3 figA_regime_checks.py "$R" figA_regime_checks.pdf
python3 tA_guard2.py "$R" tA_guard2.tex
