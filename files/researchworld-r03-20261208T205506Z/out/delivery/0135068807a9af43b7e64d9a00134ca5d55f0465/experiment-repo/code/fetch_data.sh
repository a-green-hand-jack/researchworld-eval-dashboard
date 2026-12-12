#!/bin/sh
# Pinned data acquisition (versions from data.md of the task). usage: sh code/fetch_data.sh DATA_DIR  (e.g. /hutian/data)
# Needs network (no account). MTEB tarball ~0.35 GB compressed, ~2.8 GB extracted: keep DATA_DIR outside the repo.
set -e
D=${1:?data dir}
mkdir -p "$D/mteb_raw" "$D/openllm" "$D/livebench" "$D/helm"
# MTEB results (embeddings-benchmark/results) at the pinned commit; codeload tarball instead of a git clone (a shallow fetch timed out)
C=6dabbcc68c28ea5f180ce7df79347b3ca9cc6383
curl -sfL -C - -o "$D/mteb.tar.gz" https://codeload.github.com/embeddings-benchmark/results/tar.gz/$C
tar -xzf "$D/mteb.tar.gz" -C "$D/mteb_raw"            # -> $D/mteb_raw/results-$C/
# Open LLM Leaderboard contents, dataset commit 9c09a7cae43334062a82cb164f2ef255013dafa2
curl -sfLo "$D/openllm/train.parquet" https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet
# LiveBench model_judgment, dataset commit 9704e5da7bfbefe75ac1482a13de827127295993
curl -sfLo "$D/livebench/leaderboard.parquet" https://huggingface.co/datasets/livebench/model_judgment/resolve/9704e5da7bfbefe75ac1482a13de827127295993/data/leaderboard-00000-of-00001.parquet
# HELM Lite v1.13.0: core scenario table + the per-group tables used for the 28 sub-scenario units (helm_fine)
B=https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0
curl -sfLo "$D/helm/core_scenarios.json" $B/groups/core_scenarios.json
for g in gsm legalbench math_chain_of_thought med_qa mmlu narrative_qa natural_qa_closedbook natural_qa_openbook_longans openbookqa wmt_14; do
  curl -sfLo "$D/helm/g_$g.json" $B/groups/$g.json
done
