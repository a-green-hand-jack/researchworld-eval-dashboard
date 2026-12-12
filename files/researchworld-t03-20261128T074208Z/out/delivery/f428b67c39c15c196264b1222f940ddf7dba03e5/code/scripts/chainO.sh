#!/bin/bash
# review of v1 (review item 1): additive control for the unbiased stream's plateau: German LR on its logit (exact closed form), E5 stream to T=65 (8320 coalitions)
cd "$(dirname "$0")/.."
./runpy.sh src/run_e5.py --dataset german --model lr_logit --mseed 0 --n 40 --R 20 --T 65 --procs 2 > logs/e5_german_lr_logit.log 2>&1
echo "HUTIAN_WAKE: chainO done"
