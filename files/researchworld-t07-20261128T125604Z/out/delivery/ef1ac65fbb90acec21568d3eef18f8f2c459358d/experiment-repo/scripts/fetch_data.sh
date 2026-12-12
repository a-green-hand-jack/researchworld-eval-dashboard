#!/bin/bash
# Fetch the 13 pinned score matrices (+ OLL model-name lists). Never open the repository README.
set -e
D=${1:-/hutian/data/raw}; mkdir -p $D; cd $D
C=55faff496947789f94e6b5908c77cbc3e84f81ad
B=https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/$C
for f in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math arc_challenge_models bbh_models gpqa_models ifeval_models mmlu_pro_models musr_models openllm_math_models commonsense gsm legalbench math med_qa mmlu; do
  curl -fsS -O $B/data/scores/$f.jbl
done
md5sum *.jbl > md5.txt
