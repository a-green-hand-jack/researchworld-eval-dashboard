#!/bin/sh
# Every raw table of one benchmark, in the order of the pipeline: main run (+ rho^2, ceiling), K7 ablation, source-count controls, Tier-2 Neyman allocation.
# usage: scripts/run_benchmark.sh BENCH    (BENCH in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math; from the repo root, data in $BP_DATA)
set -e
d=$(dirname "$0")
sh $d/run_main.sh "$1"
sh $d/run_ablation.sh "$1"
sh $d/run_controls.sh "$1" "$1" thin_top,thin_rand
sh $d/run_neyman.sh "$1"
