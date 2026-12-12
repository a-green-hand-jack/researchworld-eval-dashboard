#!/bin/bash
# usage: scripts/launch_llm.sh NAME NSHARDS [protocol args...]   -> NSHARDS jobs on local-compute, each writing /hutian/data/llmruns/NAME/fold_*.pkl (resumable; skip done folds)
# Language-model matrices (experiment-repo#7): lite28 (HELM Lite run level), olb2, olb1, olb12 (Open LLM Leaderboard v2, v1, both). Summarise with scripts/summarize_run.sh /hutian/data/llmruns/NAME NAME.
NAME=$1; N=$2; shift 2
for ((i = 0; i < N; i++)); do
  ht-resource run local-compute --cwd "$PWD" --note "$NAME shard $i/$N" -- python3 -u -W ignore -m src.protocol "$@" --out /hutian/data/llmruns/$NAME --shard $i/$N
done
