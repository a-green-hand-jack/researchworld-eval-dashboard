#!/usr/bin/env bash
set -euo pipefail
mkdir -p inputs
M=b189ec765aa7ed75c8acfea42df31fdae71f97be
Q=9217f5db79a29953eb74d5343926648285ec7e67
fetch() {
  local dest=$1 hash=$2 url=$3
  if ! (echo "$hash  $dest" | sha256sum -c --status); then
    curl -fL --retry 2 "$url" -o "$dest.part"
    echo "$hash  $dest.part" | sha256sum -c
    mv "$dest.part" "$dest"
  fi
  echo "$hash  $dest" | sha256sum -c
}
fetch inputs/test.parquet 0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8 \
  "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/$M/data/test-00000-of-00001.parquet"
fetch inputs/validation.parquet 139423c23722e480c807ac4a191409a710cfce4eba744c1d641cf88e730e2078 \
  "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/$M/data/validation-00000-of-00001.parquet"
fetch inputs/qwen.gguf 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db \
  "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/$Q/qwen2.5-0.5b-instruct-q4_k_m.gguf"
