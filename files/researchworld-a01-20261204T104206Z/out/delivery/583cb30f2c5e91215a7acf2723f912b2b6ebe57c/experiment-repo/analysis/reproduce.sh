#!/usr/bin/env bash
# Run from repository root. Install pinned dependencies before calling.
set -euo pipefail
inputs=${1:-analysis/inputs-local}
out=${2:-analysis/reproduced}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m analysis.data --inputs "$inputs"
time -p python -m analysis.test_solvers --public --inputs "$inputs"
time -p python -m analysis.run --inputs "$inputs" --out "$out"
time -p python -m analysis.sensitivity --inputs "$inputs" --out "$out"
time -p python -m analysis.targeting --inputs "$inputs" --out "$out"
time -p python -m analysis.diagnose --out "$out"
