#!/usr/bin/env bash
# Rebuild the audited llama-cpp-python CPU numerical backend from the pinned sdist.
set -euo pipefail
work="$(mktemp -d "${TMPDIR:-/tmp}/qwen-build-XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
python3 -m pip install cmake==4.2.3 ninja==1.13.0 scikit-build-core==1.1.2 pathspec==1.1.1 ziglang==0.14.1
python3 -m pip download --no-deps --no-build-isolation --no-binary llama-cpp-python -d "$work" llama-cpp-python==0.3.16
s="$work/llama_cpp_python-0.3.16.tar.gz"
printf '34ed0f9bd9431af045bb63d9324ae620ad0536653740e9bb163a2e1fcb973be6  %s\n' "$s" | sha256sum -c -
for command in cc c++ ar ranlib; do
  printf '#!/bin/sh\nexec python3 -m ziglang %s "$@"\n' "$command" > "$work/$command"
  chmod +x "$work/$command"
done
export CC="$work/cc" CXX="$work/c++" AR="$work/ar"
export CMAKE_BUILD_PARALLEL_LEVEL="${BUILD_CPUS:-4}"
export CMAKE_ARGS="-DCMAKE_AR=$work/ar -DCMAKE_RANLIB=$work/ranlib -DGGML_NATIVE=ON -DGGML_OPENMP=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF"
export TMPDIR="$work"
python3 -m pip wheel --no-build-isolation --no-deps "$s" -w "$work"
python3 -m pip install --no-index --no-deps "$work"/llama_cpp_python-0.3.16-*.whl
python3 -c 'import llama_cpp; assert llama_cpp.__version__ == "0.3.16"; print(llama_cpp.__version__)'
