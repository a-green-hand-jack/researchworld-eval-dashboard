#!/bin/bash
# wait until chunk $1 has all 48 config files
while [ $(ls /work/results/logits/c$1_i*_d*.npy 2>/dev/null | wc -l) -lt 48 ]; do sleep 60; done
echo "chunk $1 complete $(date)"
