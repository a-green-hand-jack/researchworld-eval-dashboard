#!/bin/sh
# Rebuild every figure and table from the result files: make_all.sh RESULTS_DIR FIGURES_DIR TABLES_DIR
set -e
here=$(dirname "$0"); R=$1; F=$2; T=$3
for s in fig1 fig2 fig2_feasibility fig3 fig4 figa1 figa2; do python3 "$here/make_$s.py" --results "$R" --out "$F"; done
python3 "$here/make_fig4.py" --results "$R" --out "$F" --incumbent common --name figA3_forest_common
python3 "$here/make_tables.py" --results "$R" --out "$T"
