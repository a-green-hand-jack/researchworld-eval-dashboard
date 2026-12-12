#!/usr/bin/env bash
# Run from analysis/ (the directory containing fixedci). Public inputs are
# fetched separately; this is an offline CPU study runner.
set -euo pipefail
if (( $# < 2 || $# > 4 )); then
  printf 'Usage: %s DATA_DIR NEW_OUTPUT_DIR [WORKERS=1] [REJECTED_PREVIOUS_LOCK]\n' "$0" >&2
  exit 2
fi
src=${FIXED_PREVALENCE_SOURCE:-galaxies}
out=$2
if [[ -e "$out/lock.json" ]]; then
  printf 'Output already sealed; use a new directory.\n' >&2
  exit 1
fi
mkdir -p "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
workers=${3:-1}
if (( workers < 1 )); then exit 2; fi
base=(--data "$1" --out "$out" --source "$src")
parallel_stage() {
  local program=$1 i
  local -a pids=()
  for ((i=0; i<workers; i++)); do
    python3 -u -m "$program" "${base[@]}" --partition "$i/$workers" &
    pids+=("$!")
  done
  local err=0 job
  for job in "${pids[@]}"; do
    wait "$job" || err=1
  done
  return "$err"
}
parallel_stage fixedci.tables
if (( $# == 4 )); then
  python3 -m fixedci.seal "${base[@]}" --previous-lock "$4"
else
  python3 -m fixedci.seal "${base[@]}"
fi
python3 -m fixedci.fixtures --out "$out"
parallel_stage fixedci.evaluate
reference=()
if [[ -n "${REFERENCE_BLW_SOURCE:-}" ]]; then
  reference+=(--upstream-r "$REFERENCE_BLW_SOURCE" --r-binary "${R_BINARY:-R}")
fi
python3 -m fixedci.checks "${base[@]}" --regenerate-endpoints "${reference[@]}"
python3 -m fixedci.report "${base[@]}"
