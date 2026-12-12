#!/bin/sh
# Fetch the pinned score matrices; writes to $1 (default data/raw)
set -e; D=${1:-data/raw}; mkdir -p $D; cd $D
B=https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/55faff496947789f94e6b5908c77cbc3e84f81ad
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math commonsense gsm legalbench math med_qa mmlu; do curl -sfLo scores_$f.jbl $B/data/scores/$f.jbl; done
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math; do curl -sfLo models_$f.jbl $B/data/scores/${f}_models.jbl; done
for f in openllm_model_list helm_model_list; do curl -sfLo $f.txt $B/data/$f.txt; done
sha256sum * > SHA256SUMS
