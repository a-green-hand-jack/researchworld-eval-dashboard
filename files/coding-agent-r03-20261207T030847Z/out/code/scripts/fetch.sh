#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
fetch() { if [[ ! -f data/$1 ]]; then curl -fL --retry 3 "$2" -o "data/$1.part"; mv "data/$1.part" "data/$1"; fi; }
fetch mteb.tar.gz https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383
fetch open.parquet 'https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet?download=true'
fetch helm.json https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json
sha256sum -c data/SHA256SUMS
