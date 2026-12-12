#!/bin/bash
# reference methods and benchpred's AIPW arithmetic on the interpolation split (split seed 0), n = 50, our draws (interpolation faithfulness rows)
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PAR=${1:-4}
for b in mmlu_pro bbh ifeval openllm_math musr gpqa arc_challenge commonsense gsm legalbench math med_qa mmlu; do
  echo "python3 -u scripts/run_outer_refs.py --bench $b --split interpolation >> logs/refs_${b}_interp.log 2>&1; python3 -u scripts/run_aipw_bpcode.py --bench $b --split interpolation >> logs/bpcode_${b}_interp.log 2>&1"
done | xargs -P $PAR -I{} bash -c "{}"
