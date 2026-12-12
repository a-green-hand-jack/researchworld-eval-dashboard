#!/usr/bin/env bash
# Run from anywhere with an explicit or local environment; all output stays in the study tree.
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=${PYTHON:-.venv/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export SOURCE_DATE_EPOCH=1796600000 FORCE_SOURCE_DATE=1
mode=${1:-analysis}
case "$mode" in
  full)
    "$PYTHON" simulate.py --fetch
    "$PYTHON" simulate.py --phase main --out results/main
    "$PYTHON" exact.py --out paper/generated ;;
  analysis) ;; # Outcome-free exact diagnostics are already archived; no data download.
  *) echo 'usage: ./reproduce.sh [analysis|full]' >&2; exit 2 ;;
esac
"$PYTHON" test_simulation.py
"$PYTHON" analyze.py --source results/main --out paper/generated --assets
(cd paper; latexmk -pdf -g -interaction=nonstopmode -halt-on-error main.tex)
"$PYTHON" verify_release.py
