#!/bin/sh
# Download the 13 score matrices (+ model lists) at the fixed commit into /work/data_raw (override with $1). ~80 MB, ~1 min.
set -e
OUT=${1:-/work/data_raw}
mkdir -p "$OUT"
B=https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/55faff496947789f94e6b5908c77cbc3e84f81ad
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math commonsense gsm legalbench math med_qa mmlu; do
  curl -sSfL -o "$OUT/$f.jbl" "$B/data/scores/$f.jbl"
done
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math; do
  curl -sSfL -o "$OUT/${f}_models.jbl" "$B/data/scores/${f}_models.jbl"
done
curl -sSfL -o "$OUT/openllm_model_list.txt" "$B/data/openllm_model_list.txt"
curl -sSfL -o "$OUT/helm_model_list.txt" "$B/data/helm_model_list.txt"
