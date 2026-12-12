#!/usr/bin/env bash
set -euo pipefail
raw="$(realpath -m "${1:?usage: fetch.sh FULL_PATH_TO_RAW_DIRECTORY}")"
mkdir -p "$raw/mteb-code"
get() {
    local url="$1" name="$2" sha="$3"
    if ! printf '%s  %s\n' "$sha" "$raw/$name" | sha256sum --status -c; then
        curl --fail --location --silent --show-error --retry 2 --max-time 1200 "$url" -o "$raw/$name.part"
        printf '%s  %s\n' "$sha" "$raw/$name.part" | sha256sum -c
        mv "$raw/$name.part" "$raw/$name"
    fi
}
get https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 mteb.tar.gz 84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f
get https://codeload.github.com/embeddings-benchmark/mteb/tar.gz/5a83aafe4e7140d0606b96f59448c704f31dbf76 mteb-code.tar.gz d9bca0bcaf3d18b02fac06e0933007b7be8c61e10f6b1bf3ef35c4d3c2aca1b5
get https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet oll.parquet f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5
tar --no-same-owner -xzf "$raw/mteb-code.tar.gz" -C "$raw/mteb-code" --strip-components=1
