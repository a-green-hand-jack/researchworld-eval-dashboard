#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
root=${1:-work/reproduction}
workers=${2:-4}
output=$root/results
raw=$root/confirmation
mkdir -p "$output"
python3 checks.py > "$output/checks.json"
python3 -m unittest test_analysis
python3 run.py configs/pilot.json "$root/pilot" --workers "$workers"
python3 run.py configs/benchmark.json "$root/benchmark" --workers "$workers"
python3 calibrate.py --raw "$root/pilot" --output "$output"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["selected"]==2' "$output/pilot_selection.json"
run_case() { python3 -u run.py "configs/$1.json" "$raw" --workers "$workers"; }
analyze_case() { python3 -u analyze.py --raw "$raw" --output "$output" --studies "$@"; }
run_case main
run_case transfer
analyze_case main transfer
for original in main transfer; do
    extension=extended
    if [[ $original == transfer ]]; then extension=transfer_extended; fi
    if python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["extension_trigger"]["triggered"] else 1)' "$output/$original/analysis.json"; then
        run_case "$extension"
        analyze_case "$extension"
        python3 stability.py --results "$output" --studies "$extension"
    fi
done
for name in freeze shuffle high_decay no_decay early_structured early_shuffle; do run_case "$name"; done
analyze_case freeze shuffle high_decay no_decay
python3 early_replay.py --raw "$raw" --output "$output"
python3 stability.py --results "$output" --studies main transfer high_decay no_decay
python3 persistence.py --results "$output"
python3 compare_primes.py --results "$output"
python3 timings.py --results "$output" --pilot "$root/pilot" --benchmark "$root/benchmark"
