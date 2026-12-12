#!/usr/bin/env bash
set -euo pipefail
mkdir -p .deps logs
if [[ ! -d .deps/llama.cpp-b5092 ]]; then
  curl -fL --retry 2 https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/b5092 -o .deps/llama.tar.gz
  echo 'd5a49636319a5399a53b2429f06cd6e28032da8af3531a52b8088e4f72dabbf9  .deps/llama.tar.gz' | sha256sum -c
  tar -xzf .deps/llama.tar.gz -C .deps
fi
.venv/bin/cmake -S .deps/llama.cpp-b5092 -B .deps/llama-build -DCMAKE_BUILD_TYPE=Release \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF \
  -DGGML_OPENMP=OFF -DGGML_NATIVE=ON -DLLAMA_CURL=OFF >logs/cmake.log 2>&1
.venv/bin/cmake --build .deps/llama-build --target llama -j 4 >logs/build.log 2>&1
g++ -std=c++17 -O3 ${INFER_FLAGS:-} code/infer.cpp -I.deps/llama.cpp-b5092/include -I.deps/llama.cpp-b5092/ggml/include \
  "$PWD/.deps/llama-build/bin/libllama.so" -Wl,-rpath,'$ORIGIN/llama-build/bin' -o "${INFER_BIN:-.deps/infer}"
