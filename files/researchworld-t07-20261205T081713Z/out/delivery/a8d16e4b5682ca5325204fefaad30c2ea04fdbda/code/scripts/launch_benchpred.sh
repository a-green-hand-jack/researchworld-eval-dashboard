#!/bin/bash
# usage: launch_benchpred.sh GROUP RUNS_EXT RUNS_INT RUNS_EXT_BIG RUNS_INT_BIG PAR PROCS TIMEOUT   (GROUP in fast|slow|irt)
# "big" = bbh, mmlu_pro (N = 5761, 12032). Results resume from per-seed checkpoints (results/benchpred_<GROUP>/ckpt).
G=$1; RE=$2; RI=$3; REB=$4; RIB=$5; PAR=${6:-2}; PROCS=${7:-4}; TO=${8:-1500}
case $G in
 fast) M=random_sampling,aipw,random_sampling_and_learn,lasso,anchor_points_weighted,anchor_points_predictor,sort_search_sum,sort_search_recursive_sum;;
 slow) M=pca,double_optimize,random_search_and_learn;;
 irt)  M=pirt,gpirt,metabench;;
esac
cd /hutian/repo; export PYTHONUNBUFFERED=1
for b in ifeval openllm_math musr arc_challenge gpqa commonsense gsm legalbench math med_qa mmlu bbh mmlu_pro; do
 for s in extrapolation interpolation; do
  big=0; if [ $b = bbh ] || [ $b = mmlu_pro ]; then big=1; fi
  if [ $s = extrapolation ]; then R=$RE; [ $big = 1 ] && R=$REB; else R=$RI; [ $big = 1 ] && R=$RIB; fi
  [ "$R" -gt 0 ] && echo "$b $s $R"
 done
done | xargs -P $PAR -L 1 bash -c 'python3 -u scripts/run_benchpred.py --bench $0 --split $1 --runs $2 --procs '$PROCS' --timeout '$TO' --methods '$M' --out results/benchpred_'$G' 2>&1 | tr "\r" "\n" | grep -E "MAE|rror|Traceback" >> logs/bp_'$G'.log'
