#!/usr/bin/env bash
# Run from any directory with the pinned Python environment activated.
set -euo pipefail
cd -- "$(dirname -- "$0")"
PYTHON_BIN=$(command -v python)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
export SOURCE_DATE_EPOCH=1796457600 FORCE_SOURCE_DATE=1
logdir="$(pwd)/replay_logs"
mkdir -p "$logdir"
with_time () { "$PYTHON_BIN" code/timed.py "$logdir/$1.json" "${@:2}"; }
with_time acquire "$PYTHON_BIN" code/acquire.py
with_time tests "$PYTHON_BIN" code/test_solver.py
with_time analyze "$PYTHON_BIN" code/analyze.py
with_time render "$PYTHON_BIN" code/render.py
"$PYTHON_BIN" code/fill_checklist.py
(
  cd paper
  "$PYTHON_BIN" ../code/timed.py "$logdir/latex.json" latexmk -g -pdf -interaction=nonstopmode -halt-on-error paper.tex > "$logdir/latex.log" 2>&1
) || { tail -60 "$logdir/latex.log"; exit 1; }
with_time verify "$PYTHON_BIN" code/verify.py --built --results | tee "$logdir/validation.json"
sha256sum -c RESULTS.sha256
