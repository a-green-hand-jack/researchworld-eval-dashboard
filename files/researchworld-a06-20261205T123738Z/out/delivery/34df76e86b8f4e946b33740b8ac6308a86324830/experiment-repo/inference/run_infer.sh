#!/usr/bin/env bash
# Atomic output install; .partial/.log files preserve failed attempts.
set -euo pipefail
D=$(realpath "$1")
I=$(realpath "$2")
O=$(realpath -m "$3")
threads=$4
shift 4
mkdir -p "$O"
export LD_LIBRARY_PATH="$D/gomp/usr/lib/x86_64-linux-gnu:$D/llama-b13007${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OMP_NUM_THREADS="$threads" OPENBLAS_NUM_THREADS=1
export LLAMA_CPU_PLUGIN="$D/llama-b13007/libggml-cpu-cascadelake.so"
for n in "$@"; do
    if [[ -s "$O/$n.csv" ]]; then continue; fi
    a=1
    while [[ -e "$O/$n.try$a.log" ]]; do a=$((a+1)); done
    p="$O/$n.try$a"
    echo "Start $n try $a threads=$threads"
    printf 'LAUNCH threads=%s\n' "$threads" > "$p.log"
    if "$D/score" "$D/qwen.gguf" "$I/$n.bin" "$p.partial" "$threads" 2>> "$p.log"; then
        mv "$p.partial" "$O/$n.csv"
        grep '^MEASURE' "$p.log"
    else
        tail -n 20 "$p.log" >&2
        exit 1
    fi
done
