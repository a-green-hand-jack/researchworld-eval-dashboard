#!/bin/sh
# From the bundle root; writes results into a separate replay directory.
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PYTHON=${PYTHON:-.venv/bin/python}
OUTPUT=${OUTPUT:-replay}
DATA=${DATA:-data}
"$PYTHON" src/acquire.py --data "$DATA"
"$PYTHON" src/test_model.py
"$PYTHON" src/run.py --data "$DATA" --out "$OUTPUT"
"$PYTHON" src/box.py --data "$DATA" --out "$OUTPUT"
"$PYTHON" src/exhibits.py --results "$OUTPUT" --out paper/generated
if [ "$OUTPUT" != results ]; then
  "$PYTHON" src/verify.py --compare results "$OUTPUT"
fi
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
"$PYTHON" src/verify.py --pdf paper/main.pdf
