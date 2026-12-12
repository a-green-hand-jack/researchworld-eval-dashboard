#!/bin/sh
# usage: make_all.sh RESULTS_DIR OUT_DIR   (figures/ of paper-repo is OUT_DIR). Each generator fails on missing input.
set -e
R=$1; O=$2; S=$(dirname "$0")/src
python3 -I $S/fig1_teaser.py "$R" "$O"
python3 -I $S/fig2_budget_map.py "$R" "$O" 3
python3 -I $S/fig2_budget_map.py "$R" "$O" 1
python3 -I $S/fig3_mechanism.py "$R" "$O"
python3 -I $S/fig5_diagnostic.py "$R" "$O"
if [ -f "$R/yardstick_summary.csv" ] && [ -f "$R/yardstick_ratio.csv" ]; then
  python3 -I $S/fig4_yardstick.py "$R" "$O"
else
  echo "Fig 4 not drawn: yardstick_summary.csv / yardstick_ratio.csv do not exist (yardstick jobs not run)"
fi
python3 -I $S/tab2_main.py "$R" "$O"
python3 -I $S/tab1_data.py "$R" "$O"
