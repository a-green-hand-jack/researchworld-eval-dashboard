#!/usr/bin/env bash
# Usage: bash run_analysis.sh RAW_CACHE OUTPUT [--offline]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
raw=$(realpath -m "${1:?specify source cache directory}")
out=$(realpath -m "${2:?specify fresh result directory}")
[[ ! -d "$out" || -z "$(ls -A "$out")" ]] || { echo 'Use a fresh output directory.' >&2; exit 2; }
cd "$here"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ ${3:-} != --offline ]]; then
  time python -u inputs.py --data "$raw" --subjects
  time python -u archive_fetch.py --data "$raw"
fi
time python -u census.py --data "$raw" --out "$out/census"
time python -u verify.py --data "$raw" --census "$out/census"
time python -u targeting.py --data "$raw" --out "$out/targeting"
time python -u sensitivity.py --data "$raw" --out "$out/sensitivity"
time python -u discrete.py --data "$raw" --out "$out/helm_item"
time python -u archive_audit.py --data "$raw" --out "$out/hf_archive"
time python -u readouts.py --data "$raw" --census "$out/census" --out "$out/readouts"
time python -u verify_readouts.py --data "$raw" --census "$out/census" --out "$out/readouts/verification.json"
time python -u verify_extras.py --data "$raw" --out "$out"
