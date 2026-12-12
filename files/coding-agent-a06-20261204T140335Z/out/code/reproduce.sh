#!/usr/bin/env bash
# Run from any directory. Each stage preserves the released cache unless explicitly overwritten.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
PY=.venv/bin/python
mkdir -p data vendor logs results
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

fetch() {
    local file=$1 url=$2 sha=$3
    if ! (echo "$sha  $file" | sha256sum -c --status); then
        curl -fLsS --retry 3 "$url" -o "$file.part"
        echo "$sha  $file.part" | sha256sum -c
        mv "$file.part" "$file"
    fi
}

get_data() {
    fetch data/test.parquet \
      https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/b189ec765aa7ed75c8acfea42df31fdae71f97be/data/test-00000-of-00001.parquet \
      0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8
    "$PY" prepare.py
}

get_engine() {
    local rev=5016b7286240d29f8f640039989b84ea3a854344
    fetch vendor/llama.tar.gz "https://codeload.github.com/ggml-org/llama.cpp/tar.gz/$rev" \
      6955797f295f9becaf01bb51cb75d9dc779906d356f5d0697ecc558ac92d2253
    mkdir -p vendor/llama
    tar -xzf vendor/llama.tar.gz --strip-components=1 -C vendor/llama
    .venv/bin/cmake -S vendor/llama -B vendor/build -DCMAKE_BUILD_TYPE=Release \
      -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
      -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_COMMON=OFF -DGGML_OPENMP=ON -DLLAMA_CURL=OFF
    .venv/bin/cmake --build vendor/build -j "${JOBS:-4}"
    g++ -std=c++17 -O3 -Ivendor/llama/include -Ivendor/llama/ggml/include infer.cpp \
        -Lvendor/build/bin '-Wl,-rpath,$ORIGIN/vendor/build/bin' -lllama -lggml -o infer_trie
}

case ${1:-help} in
    env)
        python3 -m venv .venv
        "$PY" -m pip install -r requirements.txt
        ;;
    data) get_data ;;
    engine) get_engine ;;
    infer)
        fetch data/smol.gguf \
          https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/09816acd5d99df7be770d85ea30822623dab342c/SmolLM2-135M-Instruct-Q4_K_M.gguf \
          2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d
        pin=()
        if [[ -n ${CPUSET:-} ]]; then pin=(taskset -c "$CPUSET"); fi
        "${pin[@]}" ./infer_trie data/smol.gguf data/questions.bin \
          results/predictions_reproduced.csv "${THREADS:-4}" 560 2 0 2>logs/inference_reproduced.log
        sha256sum results/predictions_reproduced.csv
        ;;
    pilot)
        fetch data/qwen.gguf \
          https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf \
          74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
        ./infer_trie data/qwen.gguf data/questions.bin results/qwen_pilot_reproduced.csv \
          "${THREADS:-4}" "${PILOT_ROWS:-47}" 2 1 --legacy 2>logs/qwen_pilot_reproduced.log
        ;;
    stats)
        "$PY" analyze.py real
        "$PY" analyze.py sim
        "$PY" render.py
        ;;
    fresh-stats)
        "$PY" analyze.py real --pred results/predictions_reproduced.csv --out results/real_reproduced.json
        "$PY" analyze.py sim --out results/sim_reproduced.json
        "$PY" render.py --real results/real_reproduced.json --sim results/sim_reproduced.json \
          --infer-log logs/inference_reproduced.log --out results/generated_reproduced
        ;;
    tests) "$PY" -m unittest -v test_analysis ;;
    pdf) (cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex) ;;
    *) echo 'Usage: ./reproduce.sh {env|data|engine|infer|pilot|stats|fresh-stats|tests|pdf}'; exit 2 ;;
esac
