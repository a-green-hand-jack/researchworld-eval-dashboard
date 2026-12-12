#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
fetch() {
  local file="$1" url="$2" expected="$3"
  if [[ ! -f "$file" ]]; then
    curl -fLsS --retry 3 "$url" -o "$file.part"
    mv "$file.part" "$file"
  fi
  printf '%s  %s\n' "$expected" "$file" | sha256sum --check
}
fetch data/mteb.tar.gz https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f
fetch data/oll.parquet https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5
fetch data/helm.json https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json 4ad809bc2138e22252e0c8b2501981ee2661b34be7bee9b66b209ab86264bcab
