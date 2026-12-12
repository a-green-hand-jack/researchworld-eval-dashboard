#!/bin/sh
# Rebuild every figure and table of the paper from the result files.
# usage (from the root of the delivery):  sh figures/code/build_all.sh [RESULTS_DIR [OUT_ROOT]]
#   defaults: RESULTS_DIR=results, OUT_ROOT=.  -> writes OUT_ROOT/figures/*.pdf and OUT_ROOT/tables/*.tex,
#   each with a .provenance.json (inputs with sha256). Needs python3 with numpy, pandas, matplotlib (see README.md).
set -e
R=${1:-results}; O=${2:-.}; D=$(dirname "$0")
mkdir -p "$O/figures" "$O/tables"
python3 "$D/make_fig1.py" --results "$R" --out "$O/figures"
python3 "$D/make_fig2.py" --results "$R" --out "$O/figures"
python3 "$D/make_fig2.py" --results "$R" --out "$O/figures" --layout appendix
python3 "$D/make_fig3.py" --results "$R" --out "$O/figures"
python3 "$D/make_fig4.py" --results "$R" --out "$O/figures"
python3 "$D/make_fig4.py" --results "$R" --out "$O/figures" --metric breadth --name figA_pairs_breadth
python3 "$D/make_fig4.py" --results "$R" --out "$O/figures" --B 100 --name figA_pairs_depth_ceiling
python3 "$D/make_fig5.py" --results "$R" --out "$O/figures"
python3 "$D/make_tables.py" --results "$R" --out "$O/tables"
