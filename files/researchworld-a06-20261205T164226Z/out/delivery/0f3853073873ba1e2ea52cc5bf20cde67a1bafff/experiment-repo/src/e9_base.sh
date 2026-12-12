#!/bin/bash
# untuned program on the 800 truth items (shared by all E9 runs)
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/pkgs HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 THREADS=4 HOME=/tmp
python3 -u src/dspy_arm.py Qwen2.5-1.5B-Instruct data out/e9_base.json base 1 50 1 50 800 0 > out/e9_base.log 2>&1
