#!/usr/bin/env bash
# Rebuild validated analysis from the declared raw root; no training or network.
set -euo pipefail
if [[ $# != 2 ]]; then echo 'usage: bash scripts/export_confirmation.sh RAW_ROOT EXPORT_DIR' >&2; exit 2; fi
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
RAW=$(realpath -- "$1")
OUT=$(realpath -m -- "$2")
cd -- "$ROOT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p -- "$OUT"
python3 -m grok.roster --plan plans/confirmation.json --panel primary --slice 0 1 >/dev/null
mapfile -t panels < <(python3 -c 'import json; print(*json.load(open("plans/confirmation.json"))["panels"],sep="\n")')
python3 -m grok.analyze --plan plans/confirmation.json --raw "$RAW" --out "$OUT" \
  --trajectories --coverage-pair primary coverage --extra-coverage-pair primary bridge
python3 -m grok.diagnostics --plan plans/confirmation.json --raw "$RAW" --out "$OUT" --panels "${panels[@]}"
python3 -m grok.display --summary "$OUT/summary.json" --out "$OUT/contrast_display.json" --primary primary --coverage coverage
python3 -m grok.audit --plan plans/confirmation.json --raw "$RAW" --results "$OUT" --panels "${panels[@]}" \
  --out "$OUT/structural-audit" --coverage-pair primary coverage
python3 - <<'PY' "$RAW"
from pathlib import Path
import sys
from grok.audit import audit_coverage
audit_coverage(Path('plans/confirmation.json'),Path(sys.argv[1]),'primary','bridge')
PY
