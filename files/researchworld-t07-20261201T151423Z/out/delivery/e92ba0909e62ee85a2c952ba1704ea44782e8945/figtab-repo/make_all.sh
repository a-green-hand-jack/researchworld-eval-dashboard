#!/bin/sh
# Regenerate every delivered figure/table from the final tidy files.
# Usage: sh make_all.sh RESULTS_DIR(results/tidy) OUT_DIR(figures)
set -e
R=$1; O=$2; mkdir -p "$O"
cd "$(dirname "$0")/src"
python3 f1_pipeline.py "$O/f1_pipeline.pdf"
python3 f2_headline.py "$R" "$O/f2_headline.pdf"
python3 f4_regime_k_S.py "$R" "$O/f4_regime_k_S.pdf"
python3 f5_regime_distance.py "$R" "$O/f5_regime_distance.pdf"
python3 f5_regime_distance.py --low "$R" "$O/f5_regime_distance_low.pdf"
python3 f6_bias_variance.py "$R" "$O/f6_bias_variance.pdf"
python3 f7_leakage.py "$R" "$O/f7_leakage.pdf"
python3 f7_leakage_paired.py "$R" "$O/f7_leakage_paired.pdf"
python3 f7_siblings.py "$R" "$O/f7_siblings.pdf"
python3 f4b_sk_diagnostic.py "$R" "$O/f4b_sk_diagnostic.pdf"
python3 tables.py "$R" "$O"
