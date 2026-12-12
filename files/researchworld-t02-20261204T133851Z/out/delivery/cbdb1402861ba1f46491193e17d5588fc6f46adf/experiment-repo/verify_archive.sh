#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
root=${1:-work/archive-verification}
raw=$root/raw
output=$root/analysis
studies=(main transfer freeze shuffle high_decay no_decay)
early=(early_structured early_shuffle)
python3 unpack_results.py --target "$raw" --studies "${studies[@]}" "${early[@]}"
python3 analyze.py --raw "$raw" --output "$output" --studies "${studies[@]}"
python3 early_replay.py --raw "$raw" --output "$output"
python3 stability.py --results "$output" --studies main transfer high_decay no_decay
python3 persistence.py --results "$output"
python3 compare_primes.py --results "$output"
for study in "${studies[@]}" "${early[@]}" main_persistence; do
    cmp "results/$study/contrasts.csv" "$output/$study/contrasts.csv"
    cmp "results/$study/case_effects.csv" "$output/$study/case_effects.csv"
done
for study in main transfer high_decay no_decay; do
    cmp "results/$study/stability_summary.csv" "$output/$study/stability_summary.csv"
done
cmp results/freeze/fork_summary.csv "$output/freeze/fork_summary.csv"
cmp results/recipe_contrasts.csv "$output/recipe_contrasts.csv"
cmp results/prime_contrasts.csv "$output/prime_contrasts.csv"
printf '%s\n' 'All archived contrasts, case effects and checked diagnostic summaries reproduced byte for byte.'
