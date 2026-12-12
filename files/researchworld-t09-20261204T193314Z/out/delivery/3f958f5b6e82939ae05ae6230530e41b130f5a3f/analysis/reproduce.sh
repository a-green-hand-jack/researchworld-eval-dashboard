#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
work=${1:-build}
workers=${WORKERS:-4}
python=${PYTHON:-python}
if [[ -e "$work" ]]; then echo "Choose a new work directory: $work already exists" >&2; exit 1; fi
mkdir -p "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
"$python" -m unittest discover -s tests -v
"$python" -m gate.run download --out "$work"
"$python" -m gate.run topology --out "$work" --workers "$workers"
"$python" -m gate.run pilot --out "$work" --workers "$workers"
"$python" -m gate.plan --pilot "$work/pilot" --out "$work/recomputed_plan.json"
"$python" - "$work/recomputed_plan.json" <<'PY'
from pathlib import Path
from sys import argv
import json
import numpy as np

def read(path):
    return json.loads(Path(path).read_text())['graphs']
a,b=read(argv[1]),read('primary_plan.json')
assert a.keys()==b.keys()
for k in a:
    assert a[k]['R']==b[k]['R'] and np.allclose(a[k]['additional_quadratic_M'],b[k]['additional_quadratic_M']),k
PY
"$python" -m gate.run primary --out "$work" --workers "$workers" --plan primary_plan.json
"$python" -m gate.run bump --out "$work" --workers "$workers"
"$python" -m gate.summarize --work "$work" --output "$work/summary" --plan primary_plan.json
"$python" -m gate.archive --work "$work" --output "$work/raw" --plan primary_plan.json
"$python" -m gate.verify --raw "$work/raw" --summary "$work/summary" --output "$work/validation.json"
