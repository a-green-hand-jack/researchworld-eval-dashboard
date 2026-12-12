#!/usr/bin/env bash
set -euo pipefail
out=${1:-raw}
mkdir -p "$out"
fetch() {
  local name=$1 url=$2 sha=$3
  if ! (cd "$out" && printf '%s  %s\n' "$sha" "$name" | sha256sum -c --status) 2>/dev/null; then
    curl -fsSL --retry 3 -o "$out/$name.part" "$url"
    (cd "$out" && printf '%s  %s.part\n' "$sha" "$name" | sha256sum -c)
    mv "$out/$name.part" "$out/$name"
  fi
}
fetch mteb.tar.gz https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f
fetch mteb-code.tar.gz https://codeload.github.com/embeddings-benchmark/mteb/tar.gz/5a83aafe4e7140d0606b96f59448c704f31dbf76 d9bca0bcaf3d18b02fac06e0933007b7be8c61e10f6b1bf3ef35c4d3c2aca1b5
fetch oll.parquet https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5
