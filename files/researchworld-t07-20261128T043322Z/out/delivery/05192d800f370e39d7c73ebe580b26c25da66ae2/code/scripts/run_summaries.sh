#!/bin/sh
# usage: scripts/run_summaries.sh <raw grid dir> <results dir> [B]; every summary file that needs the finished grid
set -e
RAW=$1; OUT=$2; B=${3:-1000}
cd "$(dirname "$0")/.."
mkdir -p "$OUT"
python3 -I scripts/10_aggregate.py "$RAW" "$OUT/cell_summary.csv" "$B"
python3 -I scripts/11_primary.py "$OUT/cell_summary.csv" "$OUT/primary.csv" > /dev/null
python3 -I scripts/11_primary.py "$OUT/cell_summary.csv" "$OUT/primary_without_pilot_exposed.csv" bbh,ifeval,gsm > /dev/null
python3 -I scripts/12_per_model_rank.py "$RAW" "$OUT"
python3 -I scripts/13_tables.py "$RAW" "$OUT"
python3 -I scripts/14_ceiling.py "$OUT/cell_summary.csv" "$OUT/ceiling.csv"
python3 -I scripts/16_rank_vs_random.py "$OUT/rank_by_split.csv" "$OUT/rank_vs_random.csv"
python3 -I scripts/22_paired_contrasts.py "$RAW" "$OUT/cell_summary.csv" "$OUT/paired_contrasts.csv" "$OUT/coverage_table.csv" "$B"
python3 -I scripts/23_pair_accuracy.py "$OUT/rank_by_split.csv" "$OUT/pair_accuracy.csv"
python3 -I scripts/15_dose_response.py "$OUT/per_model.parquet" "$OUT/dose_response.csv"
echo SUMMARIES DONE
