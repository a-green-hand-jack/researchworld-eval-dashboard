#!/usr/bin/env bash
# Fetch the public score tables and build the model x task matrices in data/ .
# Usage: bash code/get_data.sh <scratch_dir>      (about 10 min, ~1.5 GB scratch because of the git clone)
set -euo pipefail
S=${1:-/tmp/lb_data}; mkdir -p "$S/oll" "$S/helm"; R=$(cd "$(dirname "$0")/.." && pwd)
# 1. HELM MMLU v1.13.0 (79 models x 57 subjects, metric EM)
python3 "$R/code/fetch_helm.py" "$S/helm/raw" "$R/data/helm_mmlu_v1.13.0.csv"
# 2. Open LLM Leaderboard `contents` snapshot (sha 9c09a7cae43334062a82cb164f2ef255013dafa2, 2025-03-20)
curl -sSL -o "$S/oll/contents.parquet" \
  "https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet"
sha256sum "$S/oll/contents.parquet"      # expected f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5
# 3. Open LLM Leaderboard `results` snapshot (sha aa81ecc38fdc5708254b833923368970efdf5ef5, 2025-03-15)
[ -d "$S/oll_results" ] || git clone -q https://huggingface.co/datasets/open-llm-leaderboard/results "$S/oll_results"
git -C "$S/oll_results" checkout -q aa81ecc38fdc5708254b833923368970efdf5ef5
python3 "$R/code/build_oll_fine.py" "$S/oll_results" "$S/oll/contents.parquet" "$R/data/oll_fine.csv"
python3 "$R/code/build_oll_coarse.py" "$S/oll/contents.parquet" "$R/data/oll_coarse_raw.csv" "$R/data/oll_coarse_norm.csv"
