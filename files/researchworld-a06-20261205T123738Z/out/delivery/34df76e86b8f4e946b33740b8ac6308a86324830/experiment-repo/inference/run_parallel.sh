#!/usr/bin/env bash
# Run independent one-thread scoring processes within an already provisioned job.
set -euo pipefail
workers=${1:?worker count}
shift
D=$1 I=$2 O=$3
shift 3
[[ "$#" -gt 0 ]]
DIR=$(dirname "$(realpath "$0")")
printf '%s\0' "$@" | xargs -0 -n1 -P "$workers" bash "$DIR/run_infer.sh" "$D" "$I" "$O" 1
