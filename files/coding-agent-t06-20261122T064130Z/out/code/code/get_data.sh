#!/usr/bin/env bash
# Download the public data snapshots used in the paper into $BT_DATA (default /work/data), one directory per dataset, and
# verify sha256 checksums (code/data_checksums.txt; values for arena55k, nba, mtbench match those given in the task's data.md).
set -euo pipefail
S=$(cd "$(dirname "$0")" && pwd)
D=${BT_DATA:-/work/data}; H=https://huggingface.co/datasets
mkdir -p $D/arena55k $D/mtbench $D/nba $D/arena140k $D/webdev $D/judges
curl -sL -o $D/arena55k/train.csv $H/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/train.csv
curl -sL -o $D/nba/nbaallelo.csv https://raw.githubusercontent.com/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo/nbaallelo.csv
R=$H/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data
curl -sL -o $D/mtbench/human.parquet $R/human-00000-of-00001-25f4910818759289.parquet
curl -sL -o $D/mtbench/gpt4_pair.parquet $R/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet
for i in 0 1 2 3 4 5 6; do curl -sL -o $D/arena140k/train-0000$i-of-00007.parquet $H/lmarena-ai/arena-human-preference-140k/resolve/6322995ab34d7c2693e3f47dd13fa5caa0789a74/data/train-0000$i-of-00007.parquet; done
curl -sL -o $D/webdev/webdev.json $H/lmarena-ai/webdev-arena-preference-10k/resolve/7c397e652ffb8c2384e6d71d21d8388c19365fdc/data/webdev-arena-preference-10k.json
J=$H/potsawee/chatbot-arena-llm-judges/resolve/638a7e3be3078e55d2eb0b789d34749747822c49
curl -sL -o $D/judges/train.single-turn.json $J/train.single-turn.json
for j in Qwen2-72B-Instruct Meta-Llama-3-70B-Instruct Athene-70B Mistral-7B-Instruct-v0.2; do curl -sL -o $D/judges/$j.jsonl $J/llm-judges-prob-avg/$j.jsonl; done
cd $D && sha256sum -c "$S/data_checksums.txt"
