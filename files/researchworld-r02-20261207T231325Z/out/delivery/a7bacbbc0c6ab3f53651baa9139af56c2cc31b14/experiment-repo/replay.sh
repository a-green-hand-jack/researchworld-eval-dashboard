#!/usr/bin/env bash
# Run from any directory. Usage: bash replay.sh raw|full /path/to/empty/work [workers]
set -euo pipefail
base="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mode="${1:?raw or full}"
work="${2:?empty work directory}"
workers="${3:-4}"
mkdir -p -- "$work"
work="$(cd -- "$work" && pwd)"
if [[ -n "$(ls -A -- "$work")" ]]; then echo "Choose an empty work directory" >&2; exit 1; fi
cd "$base"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
case "$mode" in
  raw)
    python -m simplexbench.bundle extract --bundle raw --runs "$work/runs"
    ;;
  full)
    # Single launch per phase (no duplicate producers sharing a destination).
    python -m simplexbench.real fetch --inputs "$work/inputs"
    python -m simplexbench.fixtures --out "$work/fidelity.json"
    python -m simplexbench.run pilot --workers "$workers" --out "$work/runs"
    python -m simplexbench.real pilot --inputs "$work/inputs" --out "$work/runs"
    python -m simplexbench.run confirm --workers "$workers" --out "$work/runs" --lock execution/lock.json
    python -m simplexbench.real confirm --inputs "$work/inputs" --out "$work/runs" --lock execution/lock.json
    ;;
  *) echo 'mode must be raw or full' >&2; exit 2 ;;
esac
python -m simplexbench.pilot --runs "$work/runs" --out "$work/development"
python -m simplexbench.reduce --runs "$work/runs" --out "$work/results" --lock execution/lock.json
python -m simplexbench.verify --results "$work/results" --reference results --out "$work/verified.json"
