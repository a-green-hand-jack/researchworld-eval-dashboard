#!/usr/bin/env bash
# Construct analyzed outputs and lossless archives from a completed worker grid.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $# != 3 ]]; then
    echo 'Usage: build_analysis.sh WORKER_OUTPUT PINNED_INPUT_DIR EXPORT_DIRECTORY' >&2
    exit 2
fi
export PYTHONPATH="$root/src"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
workers="$1"; data="$2"; output="$3"
mkdir -p "$output"/{results,ledgers,checks}
python -m sparse_eval.verify "$workers" --data "$data" --fast --receipt "$output/checks/prepackage.json"
python -m sparse_eval.analyze "$workers" "$output/results" --data "$data"
python -m sparse_eval.publisher "$workers" "$output/results"
python -m sparse_eval.residuals "$workers" "$data" "$output/results"
python -m sparse_eval.independent "$workers" "$output/results" > "$output/checks/independent_primary.json"
python -m sparse_eval.precision "$root/design/confirmation.json" "$output/checks/replay_precision_planning.csv"
python -m sparse_eval.package --work "$workers" --out "$output/ledgers" --archive
printf 'Analyzed and packaged %s; recipient replay not yet checked.\n' "$output"
