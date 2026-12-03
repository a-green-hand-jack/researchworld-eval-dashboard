#!/bin/sh
# Regenerate every figure and table. Usage: make_all.sh [RESULTS_DIR [OUT_DIR]] (defaults: results, figures; run from the repo root).
# RESULTS_DIR holds copies of experiment-repo outputs. Needs numpy, pandas, matplotlib. About 20 s.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)/src"
RES="$(cd "${1:-results}" && pwd)"
OUT="$(cd "${2:-figures}" && pwd)"
cd "$SRC"
python3 f1_structure.py "$RES" "$OUT/F1_structure.pdf"
python3 f2_error_vs_k.py "$RES" "$OUT/F2_error_vs_k.pdf"
python3 f3_selection.py "$RES" "$OUT/F3_selection_effect.pdf"
python3 f4_theory.py "$RES" "$OUT/F4_theory_check.pdf"
python3 f5_forecast.py "$RES" "$OUT/F5_forecast.pdf"
python3 f6_k_fraction.py "$RES" "$OUT/F6_k_at_gap_fraction.pdf"
python3 f7_rank_sweep.py "$RES" "$OUT/F7_rank_sweep.pdf"
python3 fa1_olb.py "$RES" "$OUT/FA1_open_llm.pdf"
python3 fa2_coverage_stop.py "$RES" "$OUT/FA2_coverage_stop.pdf"
python3 f8_h2_family.py "$RES" "$OUT/F8_h2_family.pdf"
python3 fa3_h2_rank.py "$RES" "$OUT/FA3_h2_rank.pdf"
python3 fa4_helm.py "$RES" "$OUT/FA4_helm_curve.pdf"
python3 tables.py "$RES" "$OUT"
