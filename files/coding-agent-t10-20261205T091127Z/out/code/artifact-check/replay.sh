#!/usr/bin/env bash
# Rebuild scientific evidence in a fresh directory; never overwrites saved runs.
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ $# != 1 ]]; then
    echo "usage: PYTHON=/absolute/path/to/python3 $0 NEW_OUTPUT_DIR" >&2
    exit 2
fi
PYTHON=${PYTHON:-python3}
PYTHON=$(realpath -s -- "$(command -v -- "$PYTHON")")
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
export SOURCE_DATE_EPOCH=1796457600
mkdir -- "$1"
OUT=$(cd -- "$1" && pwd)
cp -r -- "$ROOT/src" "$ROOT/data" "$ROOT/vendor" "$OUT/"
mkdir -- "$OUT/evidence" "$OUT/paper"
cp -- "$ROOT"/paper/{paper.tex,appendix.tex,references.bib,neurips_2026.sty} "$OUT/paper/"
(cd -- "$OUT"
    { time "$PYTHON" src/test_intervals.py; } > evidence/test.log 2>&1
    { time "$PYTHON" src/run.py --out evidence/primary; } > evidence/primary.stdout 2> evidence/primary.time
    { time "$PYTHON" src/report.py evidence/primary paper/generated; } 2> evidence/report.time
    { time "$PYTHON" src/profile.py evidence/profile; } > evidence/profile.stdout 2> evidence/profile.time
    "$PYTHON" src/fill_checklist.py
    { time (cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex); } > evidence/build.log 2>&1
    "$PYTHON" src/verify.py "$ROOT" --compare "$OUT" | tee evidence/replay-audit.log
)
