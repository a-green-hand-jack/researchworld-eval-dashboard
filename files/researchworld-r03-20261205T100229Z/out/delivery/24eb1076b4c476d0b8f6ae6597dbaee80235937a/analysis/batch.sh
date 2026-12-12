#!/usr/bin/env bash
# One independent track per invocation; all fits are deliberately one-threaded.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
root=${1:?Usage: bash analysis/batch.sh DATA_ROOT DATASET TRACK}
dataset=${2:?MTEB or OLL (lowercase)}
track=${3:?primary, repeat, matched, or stress}
here=$(cd -- "$(dirname -- "$0")" && pwd)
run() {
    local setting=$1 repeat=$2
    python -u "$here/run.py" --dataset "$dataset" --canonical "$root/canonical" \
      --plans "$root/plans" --out "$root/results/$dataset/${setting}_r$repeat" --setting "$setting" --repeat "$repeat"
}
case "$track" in
  primary) run main 0 ;;
  repeat) run main 1; run main 2 ;;
  matched) run matched 0 ;;
  stress)
    run proxy 0
    if [[ "$dataset" == mteb ]]; then
      run thin 0; run halfgroups 0; run attempt_audit 0
    else
      run strict 0
    fi
    ;;
  *) printf 'unknown track: %s\n' "$track" >&2; exit 2 ;;
esac
