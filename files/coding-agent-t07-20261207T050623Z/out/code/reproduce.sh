#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
PY=${PYTHON:-.venv/bin/python}
if [[ ! -x "$PY" ]] && ! command -v "$PY" >/dev/null; then
  printf '%s\n' 'Create the Python environment first (see README.md), or set PYTHON.' >&2
  exit 2
fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONHASHSEED=0 SOURCE_DATE_EPOCH=1794096000
option=${1:-paper}
if [[ "$option" == full ]]; then
  "$PY" code/acquire.py
  "$PY" code/test_methods.py
  mkdir -p results
  "$PY" code/run.py --jobs "${JOBS:-4}" | tee results/production.log
elif [[ "$option" != paper ]]; then
  printf '%s\n' 'Usage: ./reproduce.sh {full|paper}' >&2
  exit 2
fi
"$PY" code/analyze.py
"$PY" code/render.py
(
  cd paper
  latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build main.tex
  cp build/main.pdf main.pdf
)
