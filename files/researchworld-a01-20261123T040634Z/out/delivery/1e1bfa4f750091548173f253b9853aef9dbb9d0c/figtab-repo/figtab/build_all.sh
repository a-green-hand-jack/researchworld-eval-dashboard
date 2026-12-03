#!/bin/sh
# usage: build_all.sh RESULTS_DIR OUT_ROOT   (OUT_ROOT = delivery root; writes figures/ and tables/)
set -e
cd "$(dirname "$0")"
R="$1"; O="$2"
for s in make_fig1 make_fig2 make_fig3 make_fig4 make_fig5 make_fig_bundled; do python3 $s.py --results "$R" --out "$O/figures"; done
[ -f "$R/aprime_slopes.csv" ] && python3 make_fig3_slopes.py --results "$R" --out "$O/figures"
python3 make_tables.py --results "$R" --out "$O/tables"
