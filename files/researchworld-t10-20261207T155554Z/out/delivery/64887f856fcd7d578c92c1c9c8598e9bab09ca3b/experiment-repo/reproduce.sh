#!/usr/bin/env bash
# From the bundle: ./reproduce.sh replay [work-dir] | ./reproduce.sh full [work-dir]
set -euo pipefail
mode=${1:?choose replay or full}
work=$(realpath -m "${2:-./work}")
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$base"
export PYTHONPATH="$base${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$work/data"
if [[ "$mode" != replay && "$mode" != full ]]; then echo "unknown mode: $mode" >&2; exit 2; fi
python3 -m auditstudy.data "$work/data"
if [[ "$mode" == full ]]; then
    python3 -m auditstudy.hypermci --data-dir "$work/data" --out "$work/tables" --rscript "${AUDIT_RSCRIPT:-Rscript}"
    python3 tests/check_exact.py --data-dir "$work/data" --table-dir "$work/tables" > "$work/exact_fixtures.json"
    python3 -u -m auditstudy.run --data-dir "$work/data" --table-dir "$work/tables" --config config/final.json --out "$work/draws" --jobs "${AUDIT_JOBS:-4}"
    draws="$work/draws"
else
    draws="$base/results/draws"
fi
python3 -m auditstudy.analyze summarize --draws "$draws" --config config/final.json --data-dir "$work/data" --out "$work/summary"
if [[ "$mode" == full && -f results/cells.csv ]]; then
    python3 tests/check_replay.py --data-dir "$work/data" --frozen results --replay "$work"
fi
