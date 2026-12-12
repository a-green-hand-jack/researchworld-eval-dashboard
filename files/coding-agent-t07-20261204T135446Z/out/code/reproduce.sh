#!/usr/bin/env bash
# Run from a clean or populated copy of the reproducibility bundle.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PYTHON=${PYTHON:-.venv/bin/python}
JOBS=${JOBS:-4}
mkdir -p results
"$PYTHON" code/download.py | tee results/download.log
"$PYTHON" code/test_design.py 2>&1 | tee results/tests.log
"$PYTHON" -u code/experiment.py --jobs "$JOBS" | tee results/run.log
"$PYTHON" -u code/report.py | tee results/report.log
"$PYTHON" code/fill_checklist.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error main.tex) 2>&1 | tee results/latexmk.log
