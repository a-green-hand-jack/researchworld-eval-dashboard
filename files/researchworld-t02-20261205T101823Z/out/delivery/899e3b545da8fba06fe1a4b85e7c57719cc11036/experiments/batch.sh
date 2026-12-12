#!/usr/bin/env bash
# Usage: bash batch.sh WORKERS --config ... --output ... [train.py filters]
set -euo pipefail
workers=$1; shift
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
seq 0 "$((workers-1))" | xargs -P "$workers" -I@ python3 -u "$(dirname "$0")/train.py" --shard "@/$workers" "$@"
