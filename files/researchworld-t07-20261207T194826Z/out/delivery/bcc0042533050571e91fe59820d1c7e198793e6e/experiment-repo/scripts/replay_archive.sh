#!/usr/bin/env bash
# From a recipient copy: extract, verify, recompute, and byte-compare science summaries.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $# -lt 1 || $# -gt 2 ]]; then
    echo 'Usage: replay_archive.sh EMPTY_WORK_DIRECTORY [PINNED_INPUT_DIR]' >&2
    exit 2
fi
work="$1"
mkdir -p "$work"
work="$(cd -- "$work" && pwd)"
if [[ -e "$work/archived" || -e "$work/report" ]]; then
    echo "Refusing to overwrite $work/archived or $work/report" >&2
    exit 2
fi
export PYTHONPATH="$root/src"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
input=()
if [[ $# == 2 ]]; then input=(--data "$2"); fi
python -m sparse_eval.package --out "$work/archived" --extract "$root"/ledgers/{publisher_openllm,row_openllm,row_helm}.zip
python -m sparse_eval.verify "$work/archived" "${input[@]}" --split-out "$work/outer_reads.json" \
    --nested-out "$work/inner_reads.json" --receipt "$work/verification.json"
python -m sparse_eval.analyze "$work/archived" "$work/report" "${input[@]}"
python -m sparse_eval.publisher "$work/archived" "$work/report"
if [[ $# == 2 ]]; then
    python -m sparse_eval.residuals "$work/archived" "$2" "$work/report"
    for file in residual_moments.csv residual_macro.csv; do cmp "$root/results/$file" "$work/report/$file"; done
fi
python -m sparse_eval.independent "$work/archived" "$work/report" > "$work/independent_primary.json"
for file in metrics.csv contrasts.csv rank_support.csv paired_rank_support.csv settings.csv bias_variance.csv geometry.csv \
    directional_diagnostics.csv publisher_sensitivity.csv publisher_pair_support.csv publisher_roster.csv publisher_receipt.json \
    primary_bundle_contrasts.npz summary_receipt.json; do
    cmp "$root/results/$file" "$work/report/$file"
done
printf 'Byte comparison passed: scientific summaries and primary bundle data (%s).\n' "$work"
