#!/usr/bin/env bash
# Submit all experiments as small (1 CPU) sharded jobs on the local-compute resource: scripts/submit.sh
cd "$(dirname "$(readlink -f "$0")")/../.."
sub() { exp=$1; k=$2; for ((i=0;i<k;i++)); do
  ht-resource run local-compute --cwd "$PWD" --cpus 1 --memory 1500 --note "$exp-$i/$k" -- \
    python3 -u code/scripts/run_exp.py "$exp" --workers 1 --shard $i --nshards $k >/dev/null; done; }
sub E1 8; sub E4 6; sub E5 6; sub E6 6; sub E2 8; sub E3 8; sub E7 5
