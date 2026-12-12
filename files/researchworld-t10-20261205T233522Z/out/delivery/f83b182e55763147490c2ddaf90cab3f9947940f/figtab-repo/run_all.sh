#!/bin/sh
# Regenerate every main-text figure and table from experiment-repo's result files.
# usage: [SOURCE_COMMIT=<experiment-repo commit>] [CELLS=...] ./run_all.sh <results_dir> <figures_dir> <tables_dir>
set -e
cd "$(dirname "$0")/src"
for s in fig1_gap_formula fig2_benchmark_null fig3_spectrum fig4_crossover; do python3 -s $s.py --results "$1" --out "$2"; done
python3 -s table1_audit.py --results "$1" --out "$3"
python3 -s table2_finite_sample.py --results "$1" --out "$3" ${CELLS:+--cells "$CELLS"}
for s in figa_coverage_map figa_c5_negative figa_capacity; do python3 -s $s.py --results "$1" --out "$2"; done
python3 -s table_a_e8.py --results "$1" --out "$3"
python3 -s check_sizes.py "$2"
for o in "$2" "$3"; do python3 -s provenance.py --results "$1" --out "$o" ${SOURCE_COMMIT:+--source-commit "$SOURCE_COMMIT"}; done
