#!/bin/sh
# Download the 13 score matrices, the model lists and the model-name lists at the pinned commit.
set -e
D=${BP_DATA:-/hutian/data_raw}; mkdir -p "$D"; cd "$D"
B=https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/55faff496947789f94e6b5908c77cbc3e84f81ad/data
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math commonsense gsm legalbench math med_qa mmlu; do curl -sfLO $B/scores/$f.jbl; done
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math; do curl -sfLO $B/scores/${f}_models.jbl; done
curl -sfLO $B/openllm_model_list.txt; curl -sfLO $B/helm_model_list.txt
sha256sum * > SHA256SUMS
