#!/usr/bin/env bash
set -euo pipefail
D=$(realpath -m "$1")
mkdir -p "$D"
fetch() {
    local name=$1 hash=$2 url=$3
    if [[ ! -s "$D/$name" ]]; then
        curl --fail --location --silent --show-error --retry 2 "$url" -o "$D/$name.partial"
        printf '%s  %s\n' "$hash" "$D/$name.partial" | sha256sum -c
        mv "$D/$name.partial" "$D/$name"
    fi
    printf '%s  %s\n' "$hash" "$D/$name" | sha256sum -c
}
DATA=https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/b189ec765aa7ed75c8acfea42df31fdae71f97be/data
MODEL=https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67
fetch test.parquet 0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8 "$DATA/test-00000-of-00001.parquet"
fetch validation.parquet 139423c23722e480c807ac4a191409a710cfce4eba744c1d641cf88e730e2078 "$DATA/validation-00000-of-00001.parquet"
fetch qwen.gguf ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e "$MODEL/qwen2.5-0.5b-instruct-q8_0.gguf"
fetch llama-bin.tar.gz c6b8e8aae5298804cb811eee195a4424464351ad2fa172eecf504a0da86fd7f1 'https://github.com/ggml-org/llama.cpp/releases/download/b13007/llama-b13007-bin-ubuntu-x64.tar.gz'
fetch llama-source.tar.gz b81181b4735c6944dd1941af3e0d209238c17452ab537a3105cdc0875bb94971 'https://codeload.github.com/ggml-org/llama.cpp/tar.gz/8f50b1db9a53059029f35bb6ae0084c01cee7b0b'
fetch libgomp.deb 48fec46bda7f5b1638b9e959889bfbc20491247d402d120bb152687eb48143d7 'https://deb.debian.org/debian/pool/main/g/gcc-12/libgomp1_12.2.0-14+deb12u1_amd64.deb'
mkdir -p "$D/llama-src"
tar -xf "$D/llama-source.tar.gz" -C "$D/llama-src" --strip-components=1
tar -xf "$D/llama-bin.tar.gz" -C "$D"
dpkg-deb -x "$D/libgomp.deb" "$D/gomp"
DIR=$(dirname "$(realpath "$0")")
python -m ziglang cc -O2 -Wno-deprecated-declarations -I"$D/llama-src/include" -I"$D/llama-src/ggml/include" "$DIR/score.c" -L"$D/llama-b13007" -lllama -lggml -o "$D/score"
