#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
PYTHON=${PYTHON:-.venv/bin/python}
if [[ $PYTHON != /* ]]; then PYTHON="$PWD/$PYTHON"; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export SOURCE_DATE_EPOCH=1796601600 TZ=UTC
export PYTHONHASHSEED=0
case "${1:-report}" in
    report) R=runs; B=bet_runs; S=results ;;
    full)
        DEST=${2:-replay}
        mkdir -p "$DEST"
        R=$DEST/runs; B=$DEST/bet_runs; S=$DEST/results
        "$PYTHON" test_exact.py
        "$PYTHON" experiment.py --out "$R" --workers "${WORKERS:-3}"
        ;;
    *) echo 'Usage: bash reproduce.sh [report | full [empty-work-directory]]' >&2; exit 2 ;;
esac
"$PYTHON" reduce.py --runs "$R" --out "$S"
if [[ ${1:-report} == full ]]; then
    "$PYTHON" betting.py --runs "$R" --out "$B" --results "$S" --workers "${WORKERS:-3}"
else
    "$PYTHON" betting.py --runs "$R" --out "$B" --results "$S" --merge-only
fi
"$PYTHON" displays.py --results "$S" --out paper/generated
"$PYTHON" checklist.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)
