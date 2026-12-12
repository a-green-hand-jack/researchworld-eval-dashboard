#!/usr/bin/env bash
# From a release root: bash repro/reproduce.sh MODE /absolute/workdir [SHARD...]
set -euo pipefail
MODE=${1:?use inputs, pilot, infer, collect, real, simulate, summarize, verify, cached, or full}
W=$(realpath -m "${2:?provide a writable work directory}")
shift 2
ROOT=$(dirname "$(realpath "$0")")
D="$W/assets"
export OPENBLAS_NUM_THREADS=${REPRO_BLAS_THREADS:-1}
mkdir -p "$W"
cd "$ROOT"
inputs() {
    bash inference/fetch.sh "$D"
    python inference/prompt.py "$D/validation.parquet" "$W/validation-inputs" --pilot
    python inference/prompt.py "$D/test.parquet" "$W/test-inputs"
    cmp frozen/panel_ids.json "$W/test-inputs/panel_ids.json"
}
pilot() {
    bash inference/run_infer.sh "$D" "$W/validation-inputs" "$W/pilot" 4 batch rerun reference
    python inference/collect.py pilot "$D/validation.parquet" "$W/validation-inputs" "$W/pilot" > "$W/pilot.json"
    bash inference/run_infer.sh "$D" "$W/validation-inputs" "$W/pilot-one-thread" 1 rerun
    python inference/collect.py compare "$W/pilot/rerun.csv" "$W/pilot-one-thread/rerun.csv" \
        --require-identical > "$W/pilot-thread-check.json"
}
infer() {
    if [[ $# == 0 ]]; then
        set -- $(seq -f '%03g' 0 31)
    fi
    if [[ "${REPRO_INFER_WORKERS:-0}" == 0 ]]; then
        bash inference/run_infer.sh "$D" "$W/test-inputs" "$W/inference" 4 "$@"
    else
        bash inference/run_parallel.sh "$REPRO_INFER_WORKERS" "$D" "$W/test-inputs" "$W/inference" "$@"
    fi
}
collect() { python inference/collect.py real "$D/test.parquet" "$W/inference" "$W/matrix"; }
real() { python -u replay/run.py real "$W/matrix/matrix.npz" "$W/real-cases" "$@"; }
simulate() { python -u replay/run.py simulate "$W/synthetic-cases" "$@"; }
summarize() { python -u replay/summarize.py "$W/summary" "$1" "$2"; }
verify() {
    python -m unittest discover -s replay -p 'test_*.py'
    python -u replay/verify.py real "$1" --matrix "$3" --summary "$W/summary"
    python -u replay/verify.py synthetic "$2" --summary "$W/summary"
}
case "$MODE" in
    inputs) inputs ;;
    pilot) pilot ;;
    infer) infer "$@" ;;
    collect) collect ;;
    real) real "$@" ;;
    simulate) simulate "$@" ;;
    summarize) summarize "$W/real-cases" "$W/synthetic-cases" ;;
    verify) verify "$W/real-cases" "$W/synthetic-cases" "$W/matrix/matrix.npz" ;;
    cached)
        (cd "$ROOT/results" && sha256sum --quiet -c SHA256SUMS)
        python inference/collect.py compare "$ROOT/results/pilot/segmented_four_thread.csv" \
            "$ROOT/results/pilot/segmented_one_thread.csv" --require-identical > "$W/pilot-thread-check.json"
        python inference/collect.py compare "$ROOT/results/pilot/rejected_multisequence.csv" \
            "$ROOT/results/pilot/unsegmented_singleton_reference.csv" > "$W/pilot-rejection-check.json"
        python inference/collect.py compare "$ROOT/results/pilot/segmented_four_thread.csv" \
            "$ROOT/results/pilot/segmented_singleton_reference.csv" --require-identical > "$W/pilot-reference-check.json"
        for check in thread rejection reference; do
            cmp "$W/pilot-$check-check.json" "$ROOT/results/pilot/$check-check.json"
        done
        summarize "$ROOT/results/real" "$ROOT/results/synthetic"
        python replay/compare_summaries.py "$ROOT/results/summary" "$W/summary"
        verify "$ROOT/results/real" "$ROOT/results/synthetic" "$ROOT/results/inference/matrix.npz"
        ;;
    full)
        inputs; pilot; infer; collect; real; simulate
        summarize "$W/real-cases" "$W/synthetic-cases"
        verify "$W/real-cases" "$W/synthetic-cases" "$W/matrix/matrix.npz"
        ;;
    *) echo "Unknown mode: $MODE" >&2; exit 2 ;;
esac
