#!/bin/bash
# benchpred's AIPW arithmetic on our draws, all benchmarks, extrapolation split n=50 (see run_aipw_bpcode.py)
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
printf "%s\n" mmlu_pro bbh ifeval openllm_math musr gpqa arc_challenge commonsense gsm legalbench math med_qa mmlu |
  xargs -P 4 -I{} bash -c "python3 -u scripts/run_aipw_bpcode.py --bench {} >> logs/bpcode_{}.log 2>&1"
