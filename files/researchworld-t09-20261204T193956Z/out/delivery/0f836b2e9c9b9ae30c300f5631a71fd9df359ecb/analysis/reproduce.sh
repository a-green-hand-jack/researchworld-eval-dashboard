#!/usr/bin/env bash
# Full CPU reproduction. Run after installing requirements.txt into a virtualenv.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
out=$(mkdir -p "${1:-gate-reproduction}" && cd -- "${1:-gate-reproduction}" && pwd)
export GATE_SNAP=${GATE_SNAP:-"$out/cache/facebook_combined.txt.gz"}
PY=${PYTHON:-python}
"$PY" -m ziglang cc -O3 -std=c17 -fPIC -shared -o "$here/boost.so" "$here/boost.c"
"$PY" "$here/checks.py" > "$out/checks.json"
"$PY" "$here/graphs.py" --snap "$GATE_SNAP"
"$PY" "$here/run.py" --stage pilot --reps 200 --output "$out/pilot" --resume
"$PY" "$here/plan.py" --pilot "$out/pilot" --out "$out/plan.json"
"$PY" "$here/run.py" --stage primary --plan "$out/plan.json" --output "$out/primary" --exact-ht --resume
"$PY" "$here/summarize.py" --primary "$out/primary" --out "$out/summary"
"$PY" "$here/diagnostics.py" --primary "$out/primary" --snap "$GATE_SNAP" --out "$out/summary"
"$PY" "$here/validate.py" --results "$out" --out "$out/manifest.json"
