#!/bin/bash
# Language-model matrices (experiment-repo#7): results/llm/ from /hutian/data/{agg,sum} runs made by scripts/launch_llm.sh + scripts/summarize_run.sh.
# Runs whose summary directory does not exist are skipped and printed. The history-only k_q files are built by scripts/build_kcv_results.sh.
# usage: bash scripts/build_llm_results.sh [OUT=results/llm]
set -e
OUT=${1:-results/llm}; A=${AGG:-/hutian/data/agg}; S=${SUM:-/hutian/data/sum}
PY="python3 -W ignore"; mkdir -p $OUT
EXP=(); TAB=(); CL=()
# run name | matrix | split | has category-held-out targets (olb1: none; 57 of its 62 columns are MMLU subtasks, so no category leaves >= 12 columns in the history)
for row in "lite28_family lite28 family 1" "lite28_model lite28 random_lomo 1" "olb12_family olb12 family 1" "olb2_family olb2 family 1" "olb1_family olb1 family 0" \
           "temporal_olb12 olb12 temporal 1" "temporal_olb2 olb2 temporal 1" "temporal_olb1 olb1 temporal 0" "org_olb2 olb2 org 1"; do
  set -- $row; [ -d $S/$1 ] || { echo "skip $1"; continue; }
  EXP+=(--spec "$2|$3|random20|$A/$1|$S/$1"); TAB+=("$2|$3|$S/$1"); CL+=("$2|$3|$A/$1|$S/$1")
  if [ $4 = 1 ]; then for c in $S/$1__cat:*; do n=${c##*__cat:}; EXP+=(--spec "$2|$3|category:$n|$A/$1|$c"); done; fi
done
# negative controls (column-permuted history; rank-1 + noise on the same mask and families)
for row in "perm_lite28_family lite28 permuted_columns" "rank1_lite28_family lite28 rank1_noise" "perm_olb12_family olb12 permuted_columns" "rank1_olb12_family olb12 rank1_noise" \
           "perm_olb2_family olb2 permuted_columns" "rank1_olb2_family olb2 rank1_noise" "perm_olb1_family olb1 permuted_columns" "rank1_olb1_family olb1 rank1_noise"; do
  set -- $row; [ -d $S/$1 ] || { echo "skip $1"; continue; }
  EXP+=(--spec "$2_$3|family|random20|$A/$1|$S/$1"); done
$PY -m src.export $OUT "${EXP[@]}"
$PY -m src.export_law_ratio $OUT
$PY -m src.export_tables $OUT "${TAB[@]}"
$PY -m src.claims $OUT/claims.csv "${CL[@]}"
echo "wrote $OUT: $(ls $OUT | tr '\n' ' ')"
