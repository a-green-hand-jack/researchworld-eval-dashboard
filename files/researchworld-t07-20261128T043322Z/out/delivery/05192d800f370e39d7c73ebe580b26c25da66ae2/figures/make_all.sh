#!/bin/sh
# Render every figure/table. usage: figures/make_all.sh [RESULTS_DIR] [OUT_DIR]
# A generator whose input file is not in RESULTS_DIR yet reports it and the rest still run; the exit status is 1 if any failed.
cd "$(dirname "$0")/.."
R=${1:-results}; O=${2:-figures}
fail=0
run() { python3 "$@" || { echo "FAILED: $*" >&2; fail=1; }; }
run figures/fig_concept.py
run figures/tab_data.py "$R" "$O"
run figures/fig_primary.py "$R" "$O"
run figures/tab_primary.py "$R" "$O"
run figures/fig_shift_methods.py "$R" "$O"
run figures/fig_doseresponse.py "$R" "$O"
run figures/fig_factorial.py "$R" "$O" 50 200
run figures/tab_ranking.py "$R" "$O" 50
run figures/tab_pair.py "$R" "$O" 50
run figures/tab_methods.py "$R" "$O"
run figures/tab_bundles.py "$R" "$O"
run figures/tab_paired.py "$R" "$O"
run figures/tab_coverage.py "$R" "$O"
run figures/tab_crosscheck.py "$R" "$O"
run figures/tab_sensitivity.py "$R" "$O"
run figures/tab_doseresponse.py "$R" "$O" 50
run figures/fig_ceiling.py "$R" "$O"
run figures/fig_ranking.py "$R" "$O" 50
run figures/fig_diagnostic.py "$R" "$O"
run figures/tab_diagnostic.py "$R" "$O"
run figures/fig_perbench.py "$R" "$O"
run figures/tab_family.py "$R" "$O"
run figures/tab_notrun.py "$R" "$O"
exit $fail
