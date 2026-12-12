#!/bin/sh
set -eu
mkdir -p data
curl -fLsS 'https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/groups/json/mmlu_subjects_accuracy.json' -o data/helm.json
curl -fLsS 'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet' -o data/openllm.parquet
curl -fLsS 'https://huggingface.co/datasets/cais/mmlu/resolve/c30699e8356da336a370243923dbaf21066bb9fe/README.md' -o data/mmlu_card.md
printf '%s\n' '52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b  data/helm.json' 'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5  data/openllm.parquet' '665eef35ecd8a89037c1e4f1e1a0d7fd4c154edc04c81cea5634ace2d3e96953  data/mmlu_card.md' | sha256sum -c
