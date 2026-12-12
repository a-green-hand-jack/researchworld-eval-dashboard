#!/usr/bin/env bash
# End to end, bare synthetic generator to derived outputs and independent audit.
# Run with declared environment and an empty output path: bash workflow.sh WORKERS OUTPUT
set -euo pipefail
here=$(realpath "$(dirname "$0")")
workers=${1:?worker count required}; out=$(realpath -m "${2:?output path required}")
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ -d "$out" && -n "$(ls -A "$out")" ]]; then
  echo "Use a fresh output directory: $out" >&2; exit 2
fi
mkdir -p "$out"
cd "$here"
bash batch.sh "$workers" --config calibration.json --regime calibration --output "$out/calibration"
python3 train.py --config calibration.json --regime smoke --horizon 500 --output "$out/smoke"
python3 analyze.py --config calibration.json --regime calibration --raw "$out/calibration" --output "$out/calibration_tables"
python3 audit.py --config calibration.json --raw "$out/calibration" --tables "$out/calibration_tables" --log "$out/calibration_audit.json"
bash batch.sh "$workers" --config locked.json --output "$out/raw"
python3 analyze.py --config locked.json --regime primary --raw "$out/raw" --output "$out/decision" --summary-only
horizon=$(python3 - "$out/decision/extension_trigger.json" <<'PY'
import json,sys
with open(sys.argv[1]) as f:
    extend = bool(json.load(f))
with open('locked.json') as f:
    spec = json.load(f)
print(spec['regimes'][0]['extension_horizon'] if extend else spec['defaults']['horizon'])
PY
)
if [[ "$horizon" == '24000' ]]; then
  bash batch.sh "$workers" --config locked.json --regime primary --output "$out/raw" --horizon "$horizon"
fi
python3 analyze.py --config locked.json --raw "$out/raw" --output "$out/tables"
python3 train.py --config locked.json --regime primary --block 1001 --arm ordinary64 --output "$out/replay" --horizon 6000
python3 train.py --config locked.json --regime primary --block 1001 --arm ordinary64 --arm freeze512 --output "$out/replay" --horizon "$horizon"
python3 audit.py --config locked.json --raw "$out/raw" --tables "$out/tables" --replay "$out/replay" --verify-weights --log "$out/audit.json"
