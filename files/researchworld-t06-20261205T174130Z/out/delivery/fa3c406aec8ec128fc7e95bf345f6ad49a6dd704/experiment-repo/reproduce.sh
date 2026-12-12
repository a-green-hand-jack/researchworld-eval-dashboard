#!/usr/bin/env bash
# Invoke from the directory containing fixedbt/, raw data goes under data/.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
SHARDS=${SHARDS:-work/replay}
RESULTS=${RESULTS:-work/replayed-results}
MODE=${MODE:-full}
PYTHON=${PYTHON:-python3}

"$PYTHON" -m fixedbt.inputs
"$PYTHON" -m unittest fixedbt.test_audit fixedbt.test_exports

stage() {
  destination=$1; shift
  if [[ ! -f "$SHARDS/$destination/run.json" ]]; then
    "$PYTHON" -m fixedbt.run --out "$SHARDS/$destination" "$@"
  fi
}
stage core --stage core
if [[ "$MODE" != core ]]; then
  stage noise --stage noise
  stage bootstrap --stage bootstrap
fi
if [[ "$MODE" == full ]]; then
  pipeline() {
    stage "panel-$1" --stage panel --start "$2" --stop "$3"
    stage "question-$4" --stage question --start "$5" --stop "$6"
  }
  pipeline 01 1 25 00 0 250 & p0=$!
  pipeline 25 25 50 25 250 500 & p1=$!
  pipeline 50 50 75 50 500 750 & p2=$!
  pipeline 75 75 100 75 750 1000 & p3=$!
  fail=0
  for pid in "$p0" "$p1" "$p2" "$p3"; do wait "$pid" || fail=1; done
  [[ "$fail" -eq 0 ]]
fi
"$PYTHON" -m fixedbt.reduce --shards "$SHARDS" --out "$RESULTS" --mode "$MODE"
"$PYTHON" -m fixedbt.verify --results "$RESULTS"
