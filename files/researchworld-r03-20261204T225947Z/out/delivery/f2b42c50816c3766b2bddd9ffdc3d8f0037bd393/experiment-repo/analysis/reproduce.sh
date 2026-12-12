#!/usr/bin/env bash
set -euo pipefail
# Run from anywhere; defaults are within the user's local working directory, not the source tree.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(realpath -m "${1:-./analysis-work}")"
parallel="${JOBS:-4}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
export PYTHONPATH="$root/src${PYTHONPATH:+:$PYTHONPATH}"
cd "$root"
mkdir -p "$work"/{raw,prepared,runs,results}
bash fetch.sh "$work/raw"
python3 -m unittest discover -s tests -v
python3 -u src/ingest.py --raw "$work/raw" --out "$work/prepared"
python3 -u src/cohort.py --raw "$work/raw" --prepared "$work/prepared"
datasets=(mteb oll mteb_verified mteb_broad mteb_unknown_block mteb_dense mteb_logged_version mteb_related_tasks oll_broad)
for d in "${datasets[@]}"; do
    for s in 6143 14219 27103; do
        printf '%s\t%s\n' "$d" "$s"
    done
done | xargs -n2 -P"$parallel" bash -c '
    set -euo pipefail
    work="$0"; d="$1"; s="$2"
    flags=()
    [[ "$d" == mteb || "$d" == oll ]] || flags+=(--sensitivity)
    python3 -u src/run.py --dataset "$d" --seed "$s" --prepared "$work/prepared" --output "$work/runs" "${flags[@]}"
' "$work"
python3 -u src/validate.py --prepared "$work/prepared" --runs "$work/runs" --output "$work/results" --datasets "${datasets[@]}"
python3 -u src/summarize.py --prepared "$work/prepared" --runs "$work/runs" --output "$work/results" --datasets "${datasets[@]}"
python3 -u src/diagnostics.py --prepared "$work/prepared" --runs "$work/runs" --output "$work/results" --datasets "${datasets[@]}"
python3 -u src/synthetic.py --output "$work/results"
python3 -u src/panel_overlap.py --runs "$work/runs" --output "$work/results"
