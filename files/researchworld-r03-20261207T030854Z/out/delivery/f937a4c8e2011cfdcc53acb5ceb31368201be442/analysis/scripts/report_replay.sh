#!/usr/bin/env bash
# Recompute statistics from frozen per-case derived data (no network/raw scores).
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 1 ]]; then echo "usage: $0 NEW_REPORT_DIRECTORY" >&2; exit 64; fi
work=$(realpath -m "$1")
if [[ -e "$work" ]]; then echo "Use a new report directory: $work" >&2; exit 64; fi
mkdir -p "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m benchprobe.binding
python3 -m benchprobe.audit --input shards --out "$work/audit" --report-replay
python3 -m benchprobe.reduce --input shards --out "$work/results"
python3 -m benchprobe.fit_audit --input shards --out "$work/results/fit_diagnostics.json"
python3 -m benchprobe.explore_frontier --results "$work/results"
