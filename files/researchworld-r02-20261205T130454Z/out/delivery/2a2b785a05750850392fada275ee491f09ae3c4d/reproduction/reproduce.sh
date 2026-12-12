#!/usr/bin/env bash
# Run from any directory. First arg is an empty output directory, second is
# the number of independent one-thread tasks to run in parallel (default 1).
set -euo pipefail
out="${1:?usage: reproduce.sh NEW_DIRECTORY [WORKERS]}"
workers="${2:-1}"
mkdir -p "$out"
out="$(cd "$out"; pwd)"
if [[ -n "$(ls -A "$out")" ]]; then
    echo 'Refusing a nonempty output directory' >&2
    exit 1
fi
if [[ ! "$workers" =~ ^[1-9][0-9]*$ ]]; then
    echo 'WORKERS must be a positive integer' >&2
    exit 1
fi
src="$(cd "$(dirname "$0")"; pwd)"
cd "$src"
mkdir "$out/data" "$out/tables" "$out/logs"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
export OUT="$out"
export PY="${PYTHON:-python3}"

{ printf 'fixed %s - -\n' strong weak boundary interior equivalence
  printf 'fitted binary 0 256\n'
  printf 'fitted smooth %s %s\n' 0 64 64 128 128 192 192 256
} | xargs -P "$workers" -n4 bash -c '
  set -euo pipefail
  part=$1 case=$2 first=$3 last=$4
  log="$OUT/logs/${part}-${case}-${first}.log"
  if [[ "$part" == fixed ]]; then
      { time "$PY" -u fixed.py --case "$case" --out "$OUT/data"; } > "$log" 2>&1
  else
      { time "$PY" -u fitted.py --dgp "$case" --start "$first" --stop "$last" --out "$OUT/data"; } > "$log" 2>&1
  fi
' _
{ time "$PY" -u sensitivity.py "$out/data"; } > "$out/logs/sensitivity.log" 2>&1
{ time "$PY" -u verify.py "$out/data"; } | tee "$out/logs/verification.log"
{ time "$PY" -u summarize.py "$out/data" "$out/tables"; } > "$out/logs/summary.log" 2>&1
printf 'Completed reproducible outputs: %s\n' "$out"
