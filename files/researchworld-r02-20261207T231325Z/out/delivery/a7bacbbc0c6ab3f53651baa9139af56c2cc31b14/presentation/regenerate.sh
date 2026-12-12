#!/usr/bin/env bash
# Run from the paper root with the presentation environment active.
set -euo pipefail
if (( $# < 1 || $# > 2 )); then
    printf 'Usage: bash presentation/regenerate.sh EMPTY_OUTPUT [RAW_SHARD_ROOT]\n' >&2
    exit 2
fi
if [[ ! -f presentation/scripts/build_exhibits.py || ! -f reproduction/results/estimates.csv ]]; then
    printf 'Run from the paper root with the delivered reproduction/ tree.\n' >&2
    exit 2
fi
out=$1
shards=()
if (( $# == 2 )); then
    if [[ ! -f "$2/confirm/CIFAR10H-N099/CIFAR10H-FIXED.npz" ]]; then
        printf 'RAW_SHARD_ROOT must contain confirm/CIFAR10H-N099/CIFAR10H-FIXED.npz (e.g. decoded-work/runs).\n' >&2
        exit 2
    fi
    shards=(--shards "$2")
fi
mkdir -p -- "$out"
if [[ -n "$(ls -A -- "$out")" ]]; then
    printf 'Choose an empty exhibit output directory.\n' >&2
    exit 2
fi
export PYTHONPATH="$PWD/reproduction" PYTHONDONTWRITEBYTECODE=1
inputs=(--results reproduction/results --revision f83d3d9cea272e2aa571536fcf486f30452fe328 --out "$out")
for exhibit in choice-contrasts choice-summary transport; do
    python presentation/scripts/build_exhibits.py "$exhibit" "${inputs[@]}"
done
python presentation/scripts/build_exhibits.py protection-and-blindness "${inputs[@]}" \
    --outcome-check 'HX-B=HX-P/true-interior' --probe-check 'HX-B=HX-P/interior-probes'
python presentation/scripts/build_exhibits.py cifar10h "${inputs[@]}" "${shards[@]}"
if [[ -n ${PRESENTATION_SKILLS:-} ]]; then
    python presentation/scripts/appendix.py "${inputs[@]}" --skills "$PRESENTATION_SKILLS"
    python presentation/scripts/audit_main.py "$out" --skills "$PRESENTATION_SKILLS" > "$out/ledgers/main-audit.json"
else
    python presentation/scripts/appendix.py "${inputs[@]}"
fi
