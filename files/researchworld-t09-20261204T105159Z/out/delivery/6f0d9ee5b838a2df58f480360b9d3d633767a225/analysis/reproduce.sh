#!/bin/sh
set -eu
cd "$(dirname "$0")"
workers=${1:-4}
out=${2:-work}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m gate.tests
python -m gate.simulate --phase pilot --output "$out/pilot" --workers "$workers"
python -m gate.planning --pilot-dir "$out/pilot" --plan "$out/primary_plan.json"
python -m gate.simulate --phase primary --output "$out/primary" --plan "$out/primary_plan.json" --workers "$workers"
python -m gate.summarize --draw-dir "$out/primary" --output "$out/tables" --plan "$out/primary_plan.json" --workers "$workers"
