#!/bin/sh
# Regenerate every figure and table from the results of experiment-repo.  Usage: run_all.sh OUT_DIR [RESULTS_DIR]
# Needs matplotlib 3.11 with TeX Live (pdflatex, newtx) for the pgf backend (Type 1 fonts).  About 1-2 minutes on 2 CPUs.
set -e
cd "$(dirname "$0")"; OUT=${1:?out dir}; mkdir -p "$OUT"; RES=${2:-}
for s in fig_frontier fig_depth fig_breadth fig_m fig_confidence fig_calib fig_calib_reach fig_predict tab_verdicts tab_r3 tab_units tab_e5 tab_boards extra/fig2_price_map extra/fig4_forest; do
  echo "== $s"; python3 $s.py "$OUT" $RES
done
