#!/bin/bash
# Outer runs that need only the n=50 selection (results/selected_n50.json): reference methods, ceilings, n sweep (20/100/200), dedup.
# usage: run_outer_exploratory.sh PAR
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PAR=${1:-8}; mkdir -p logs
B="mmlu_pro bbh ifeval openllm_math musr gpqa arc_challenge commonsense gsm legalbench math med_qa mmlu"
for b in $B; do
  echo "python3 -u scripts/run_outer_refs.py --bench $b >> logs/refs_$b.log 2>&1"
  echo "python3 -u scripts/run_ceilings.py --bench $b >> logs/ceil_$b.log 2>&1"
done > /tmp/cmds_expl.txt
for n in 100 20 200; do for b in $B; do echo "python3 -u scripts/run_outer.py --bench $b --n $n --sel_n 50 >> logs/outer_${b}_n$n.log 2>&1"; done; done >> /tmp/cmds_expl.txt
for b in $B; do echo "python3 -u scripts/run_outer.py --bench $b --dedup >> logs/outer_${b}_dedup.log 2>&1"; done >> /tmp/cmds_expl.txt
xargs -P $PAR -I{} bash -c "{}" < /tmp/cmds_expl.txt
