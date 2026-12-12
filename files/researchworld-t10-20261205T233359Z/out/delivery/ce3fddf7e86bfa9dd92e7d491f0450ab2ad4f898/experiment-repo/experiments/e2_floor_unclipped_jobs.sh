#!/bin/bash
# E2 unclipped floor (experiment-repo#13): sets in parallel, then the merge
cd "$(dirname "$0")/.."
for s in "$@"; do python3 experiments/e2_floor_unclipped.py $s > results/e2_unclipped_$s.log 2>&1 & done
wait
echo "HUTIAN_DONE e2 unclipped: $*"
