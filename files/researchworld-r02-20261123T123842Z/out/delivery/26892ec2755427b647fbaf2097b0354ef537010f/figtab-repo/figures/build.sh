#!/bin/sh
# usage: figures/build.sh [RESULTS_DIR]   (default: results/ at the delivery root). Writes figures/*.pdf, tables/*.tex.
set -e
H=$(cd "$(dirname "$0")" && pwd); R=${1:-$H/../results}
for s in 1_teaser 2_validity 3_regime 5_cifar 6_repair 7_closure 8_county A1_rule A2_zero; do python3 "$H/make_fig$s.py" --results "$R"; done   # 5_cifar also writes fig10, 7_closure also writes fig9
# Fig 4 is drawn only when experiment-repo has delivered the E10 factorial table
[ -f "$R/e10_cells.csv" ] && python3 "$H/make_fig4_attribution.py" --results "$R"
for s in table1_methods table2_rule table3_trackb table4_regret; do python3 "$H/../tables/make_$s.py" --results "$R"; done
python3 "$H/check_figs.py" "$H"/fig*.pdf
