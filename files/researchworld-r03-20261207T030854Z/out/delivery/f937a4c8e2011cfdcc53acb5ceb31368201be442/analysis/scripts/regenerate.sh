#!/usr/bin/env bash
# Run from the analysis directory or the experiment repository root.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 1 ]]; then echo "usage: $0 NEW_WORK_DIRECTORY" >&2; exit 64; fi
work=$(realpath -m "$1")
if [[ -e "$work" ]]; then echo "Use a new work directory: $work" >&2; exit 64; fi
mkdir -p "$work"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m benchprobe.binding
# Optional, already-provisioned offline transport cache; every file is still hashed.
if [[ -n "${PROBE_RAW_CACHE:-}" ]]; then
    mkdir "$work/raw"
    for asset in mteb.tar.gz mteb_definitions.tar.gz oll.parquet oll_card.md; do
        cp --reflink=auto "$PROBE_RAW_CACHE/$asset" "$work/raw/$asset"
    done
fi
python3 -m benchprobe.fetch --raw "$work/raw"
python3 -m benchprobe.extract --raw "$work/raw" --out "$work/inventory" --local "$work/local"
python3 -m benchprobe.splits --inventory "$work/inventory" --out "$work/splits"
for s in mteb oll; do
    cmp "data/design/${s}_splits.json" "$work/splits/${s}_splits.json"
    cmp "data/inventory/${s}_inventory.json" "$work/inventory/${s}_inventory.json"
done
python3 -m benchprobe.theory --out "$work/theory.json"
python3 -m benchprobe.precision --out "$work/precision.json"
python3 -m unittest discover -s tests -v
python3 -m benchprobe.replay plan --phase production --out "$work/shards"
# Workers use one numerical thread each, with no more than four CPU workers.
for suite in mteb oll; do
    for fold in 0 1 2 3 4; do printf '%s:%s\n' "$suite" "$fold"; done
done | xargs -P "${PROBE_WORKERS:-4}" -n 1 bash -c '
    pair="$1"
    python3 -u -m benchprobe.replay run --suite "${pair%:*}" --fold "${pair#*:}" \
        --phase production --out "$0/shards" --local "$0/local"
' "$work"
python3 -m benchprobe.audit --input "$work/shards" --out "$work/audit"
python3 -m benchprobe.reduce --input "$work/shards" --out "$work/results"
python3 -m benchprobe.fit_audit --input "$work/shards" --out "$work/results/fit_diagnostics.json"
python3 -m benchprobe.explore_frontier --results "$work/results"
python3 -m benchprobe.trace --input "$work/shards" --local "$work/local" --out "$work/worked_case.json"
