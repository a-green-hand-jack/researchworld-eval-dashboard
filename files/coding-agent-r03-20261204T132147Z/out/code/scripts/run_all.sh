#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-.venv/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0 MPLBACKEND=Agg
mkdir -p outputs
stage() {
  local name="$1"
  shift
  { time "$@"; } 2>&1 | tee "outputs/$name.log"
}
stage download bash scripts/download.sh
stage build "$PYTHON" scripts/build_data.py
stage theory "$PYTHON" scripts/check_theory.py
stage run "$PYTHON" scripts/experiment.py
stage cap "$PYTHON" scripts/cap_check.py
stage summarize "$PYTHON" scripts/summarize.py
stage latex bash -c 'cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex'
stage verify "$PYTHON" scripts/verify.py
