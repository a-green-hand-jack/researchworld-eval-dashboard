#!/bin/sh
# Copy a working directory RES (solver output, tables, per-case parquet) into the delivered results/ of this tree; results/ itself can serve as RES (RESULTS_ROOT).
# usage: sh code/scripts/collect_results.sh RES
RES=$(cd "${1:?usage: collect_results.sh RES}" && pwd); HERE=$(cd "$(dirname "$0")/../.." && pwd)
[ "$RES" = "$HERE/results" ] && { echo "RES is results/ already"; exit 0; }
mkdir -p $HERE/results && rsync -a --exclude '__pycache__' --exclude '*.pyc' $RES/ $HERE/results/
