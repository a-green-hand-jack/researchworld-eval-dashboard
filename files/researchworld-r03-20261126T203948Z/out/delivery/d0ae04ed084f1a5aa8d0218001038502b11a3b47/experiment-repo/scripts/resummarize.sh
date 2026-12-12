#!/bin/bash
# usage: scripts/resummarize.sh [NAME ...]  -> re-run src.summarize (not src.aggregate) for the given run names (default: every directory in /hutian/data/sum without __cat:)
set -e
cd "$(dirname "$0")/.."
NAMES=("$@"); [ ${#NAMES[@]} -gt 0 ] || NAMES=($(ls /hutian/data/sum | grep -v '__cat:'))
for N in "${NAMES[@]}"; do
  python3 -W ignore -m src.summarize /hutian/data/agg/$N /hutian/data/sum/$N --B 1000 --prefix rand
  for d in /hutian/data/sum/${N}__cat:*; do [ -d "$d" ] || continue; c=${d##*__}
    python3 -W ignore -m src.summarize /hutian/data/agg/$N $d --B 1000 --prefix $c; done
done
