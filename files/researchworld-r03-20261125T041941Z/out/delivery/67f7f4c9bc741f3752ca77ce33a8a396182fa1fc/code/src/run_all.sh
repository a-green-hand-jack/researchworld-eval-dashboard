#!/bin/sh
# Every experiment run behind the tables and figures, one command per line (arguments are those recorded in results/raw/*.meta.json).
# usage (from the repository root):  sh src/run_all.sh [list|run]     "list" prints the commands, "run" executes them sequentially
# Single-threaded BLAS; runtimes on one core: small boards 1-10 min per run, mteb_wide / olb_* LOFO 15-30 min (see README).
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
SRC="$(dirname "$0")"
mode=${1:-list}
emit() { if [ "$mode" = run ]; then sh -c "$1"; else echo "$1"; fi; }
P="python3 $SRC"
mkdir -p results/raw logs
# 1. main grid: selectors x imputers x k, every board and split (suite.txt: name + run_experiment arguments)
while read n args; do
  emit "$P/run_experiment.py $args"
  emit "$P/run_floor.py $args"                               # k = N floor
  emit "$P/run_meta.py $(echo "$args" | sed -E 's/--transform [^ ]+//')"   # metadata-only comparator
done < "$SRC/suite.txt"
# 2. score transforms (E1/E3 robustness): logit and rank-normal on the LOFO split
for b in mteb_eng mteb_wide olb2_head6 olb_head6; do
  extra=""; case $b in olb*) extra="--kfold 10 --max_test 600";; esac
  for t in logit rank; do emit "$P/run_experiment.py --board $b --split lofo --transform $t $extra"; done
done
emit "$P/run_experiment.py --board olb_mmlu57 --split lofo --transform logit --kfold 10 --max_test 300"
# 3. conditions (E7) on mteb_eng LOFO: history size M, extra MCAR missingness, dense-block threshold
SEL="--selectors random,practitioner,D,Aout,greedy_reg,kmedoids,oracle --imputers mean,fa1,fa,knn,kernel,ens"
for m in 40 80 120 160; do emit "$P/run_experiment.py --board mteb_eng --split lofo --mmax $m $SEL --tag _M$m"; done
for q in 20 40 60; do emit "$P/run_experiment.py --board mteb_eng --split lofo --miss 0.$(echo $q | cut -c1) $SEL --tag _miss$q"; done
for o in 20 30 41; do emit "$P/run_experiment.py --board mteb_eng --split lofo --minobs $o $SEL --tag _mo$o"; done
# 4. fixed-target (partition) protocol, experiment-repo#11 finding 1: per fold a random half of the benchmarks are candidates, the other half the targets of every selector.
#    One run per (board, split, part_seed); seeds: 0-4 on the larger boards (0-2 on the temporal OLB-v1 boards and olb2_sub), 0-7 / 0-9 on the small ones. src/partjob.sh holds the selector / imputer lists.
part() { b=$1; s=$2; n=$3; shift 3; i=0; while [ $i -lt $n ]; do emit "sh $SRC/partjob.sh $b $s $i $*"; i=$((i+1)); done; }
part mteb_eng lofo 5; part mteb_eng temporal 5; part mteb_wide lofo 5; part mteb_wide temporal 5
part olb_all62 lofo 5 --kfold 10 --max_test 300; part olb_all62 temporal 3 --max_test 300
part olb_mmlu57 lofo 5 --kfold 10 --max_test 300; part olb_mmlu57 temporal 3 --max_test 300
part olb_head6 lofo 10 --kfold 10 --max_test 600; part olb_head6 temporal 10 --max_test 600
part olb2_head6 lofo 10 --kfold 10 --max_test 600; part olb2_head6 temporal 10 --max_test 600
part olb2_sub lofo 5 --kfold 10 --max_test 600; part olb2_sub temporal 3 --max_test 300
part helm_lite lofo 8 --kfold 10
part bcb_complete lofo 8; part bcb_complete temporal 8; part bcb_instruct lofo 8; part bcb_instruct temporal 8
# 5. E1b: what the MMLU-subject block is worth (olb_all62)
E="--board olb_all62 --split lofo --kfold 10 --max_test 300"
emit "$P/run_experiment.py $E --cand arc,hellaswag,truthfulqa --targets winogrande,gsm8k --tag _E1b_nosub"
emit "$P/run_experiment.py $E --cand @rest --targets @mmlu --tag _E1b_rest2sub"
emit "$P/run_experiment.py $E --cand @mmlu --targets @rest --tag _E1b_sub2rest"
emit "$P/run_experiment.py $E --cand @mmlu,arc,hellaswag,truthfulqa --targets winogrande,gsm8k --tag _E1b_withsub"
# 6. fixed factor rank instead of cross-validated rank (design choice robustness), mteb_eng LOFO
for r in 2 4 8 16; do emit "$P/run_experiment.py --board mteb_eng --split lofo --rank $r --selectors random,practitioner,D,A,Aout,greedy_reg,kmedoids --imputers mean,fa1,fa,knn,kernel,ens --tag _r$r"; done
# 7. shift-aware stopping, rho mechanism, ensemble transfer (Brief rev. 3; experiment-repo#7)
# 7a. window runs: history before the window start, test inside it (pseudo-temporal blocks (0.25,0.5] and (0.5,0.75] of the dense dates)
emit "$P/run_experiment.py --board mteb_eng --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board mteb_eng --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --n_random 5 --tag _w50"
emit "$P/run_experiment.py --board mteb_wide --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board mteb_wide --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --n_random 5 --tag _w50"
emit "$P/run_experiment.py --board olb2_head6 --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --max_test 600 --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board olb2_head6 --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --max_test 600 --n_random 5 --tag _w50"
emit "$P/run_experiment.py --board olb_all62 --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --max_test 300 --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board olb_all62 --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --max_test 300 --n_random 5 --tag _w50"
emit "$P/run_experiment.py --board olb_head6 --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --max_test 600 --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board olb_head6 --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --max_test 600 --n_random 5 --tag _w50"
emit "$P/run_experiment.py --board olb_mmlu57 --split window --win 0.25,0.5 --selectors Aout --imputers fa,kernel,knn,ens --max_test 300 --n_random 5 --tag _w25"
emit "$P/run_experiment.py --board olb_mmlu57 --split window --win 0.5,0.75 --selectors Aout --imputers fa,kernel,knn,ens --max_test 300 --n_random 5 --tag _w50"
# 7b. fixed factor rank 1..40 (rho vs rank), LOFO and temporal, mteb_eng and mteb_wide
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 1 --selectors Aout,random --imputers fa --n_random 2 --tag _rho1"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 12 --selectors Aout,random --imputers fa --n_random 2 --tag _rho12"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 16 --selectors Aout,random --imputers fa --n_random 2 --tag _rho16"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 2 --selectors Aout,random --imputers fa --n_random 2 --tag _rho2"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 24 --selectors Aout,random --imputers fa --n_random 2 --tag _rho24"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 32 --selectors Aout,random --imputers fa --n_random 2 --tag _rho32"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 4 --selectors Aout,random --imputers fa --n_random 2 --tag _rho4"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 40 --selectors Aout,random --imputers fa --n_random 2 --tag _rho40"
emit "$P/run_experiment.py --board mteb_eng --split lofo --rank 8 --selectors Aout,random --imputers fa --n_random 2 --tag _rho8"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 1 --selectors Aout,random --imputers fa --n_random 2 --tag _rho1"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 12 --selectors Aout,random --imputers fa --n_random 2 --tag _rho12"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 16 --selectors Aout,random --imputers fa --n_random 2 --tag _rho16"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 2 --selectors Aout,random --imputers fa --n_random 2 --tag _rho2"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 24 --selectors Aout,random --imputers fa --n_random 2 --tag _rho24"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 32 --selectors Aout,random --imputers fa --n_random 2 --tag _rho32"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 4 --selectors Aout,random --imputers fa --n_random 2 --tag _rho4"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 40 --selectors Aout,random --imputers fa --n_random 2 --tag _rho40"
emit "$P/run_experiment.py --board mteb_eng --split temporal --rank 8 --selectors Aout,random --imputers fa --n_random 2 --tag _rho8"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 1 --selectors Aout,random --imputers fa --n_random 2 --tag _rho1"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 12 --selectors Aout,random --imputers fa --n_random 2 --tag _rho12"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 16 --selectors Aout,random --imputers fa --n_random 2 --tag _rho16"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 2 --selectors Aout,random --imputers fa --n_random 2 --tag _rho2"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 24 --selectors Aout,random --imputers fa --n_random 2 --tag _rho24"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 32 --selectors Aout,random --imputers fa --n_random 2 --tag _rho32"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 4 --selectors Aout,random --imputers fa --n_random 2 --tag _rho4"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 40 --selectors Aout,random --imputers fa --n_random 2 --tag _rho40"
emit "$P/run_experiment.py --board mteb_wide --split lofo --rank 8 --selectors Aout,random --imputers fa --n_random 2 --tag _rho8"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 1 --selectors Aout,random --imputers fa --n_random 2 --tag _rho1"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 12 --selectors Aout,random --imputers fa --n_random 2 --tag _rho12"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 16 --selectors Aout,random --imputers fa --n_random 2 --tag _rho16"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 2 --selectors Aout,random --imputers fa --n_random 2 --tag _rho2"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 24 --selectors Aout,random --imputers fa --n_random 2 --tag _rho24"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 32 --selectors Aout,random --imputers fa --n_random 2 --tag _rho32"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 4 --selectors Aout,random --imputers fa --n_random 2 --tag _rho4"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 40 --selectors Aout,random --imputers fa --n_random 2 --tag _rho40"
emit "$P/run_experiment.py --board mteb_wide --split temporal --rank 8 --selectors Aout,random --imputers fa --n_random 2 --tag _rho8"
# 7c. random selector under every imputer (kernel, ens too) on the boards with N > 45, for the ensemble-transfer contrast
emit "$P/run_experiment.py --board mteb_wide --split lofo --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 2"
emit "$P/run_experiment.py --board mteb_wide --split temporal --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 2"
emit "$P/run_experiment.py --board olb_all62 --split lofo --kfold 10 --max_test 600 --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 1"
emit "$P/run_experiment.py --board olb_mmlu57 --split lofo --kfold 10 --max_test 600 --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 1"
emit "$P/run_experiment.py --board olb_all62 --split temporal --max_test 300 --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 2"
emit "$P/run_experiment.py --board olb_mmlu57 --split temporal --max_test 300 --selectors random --imputers fa,kernel,knn,ens --rand_all 1 --tag _randens --n_random 2"
# 7d. E8: adaptive (query-by-committee) selector vs static A-out, nonlinear imputers
emit "$P/run_experiment.py --board mteb_eng --split temporal --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board mteb_eng --split lofo --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board mteb_wide --split temporal --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board mteb_wide --split lofo --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board olb_head6 --split temporal --max_test 300 --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board olb_head6 --split lofo --kfold 10 --max_test 600 --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board olb_mmlu57 --split temporal --max_test 300 --selectors adapt --imputers fa,kernel,knn,ens --tag _adapt"
emit "$P/run_experiment.py --board mteb_eng --split temporal --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board mteb_eng --split lofo --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board mteb_wide --split temporal --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board mteb_wide --split lofo --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board olb_head6 --split temporal --max_test 300 --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board olb_head6 --split lofo --kfold 10 --max_test 600 --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
emit "$P/run_experiment.py --board olb_mmlu57 --split temporal --max_test 300 --selectors adapt_local --imputers fa,kernel,knn,ens --tag _adaptlocal"
# 9. (experiment-repo#11, finding 4) an earlier window (10%, 25%] as calibration block of the window-calibrated stopping rule for the block (25%, 50%]: analyze_stopping_shift.py reads it as B3_pseudo
for b in mteb_eng mteb_wide olb2_head6 olb_all62 olb_head6 olb_mmlu57; do
  case $b in olb2_head6|olb_head6) mt="--max_test 600";; olb_all62|olb_mmlu57) mt="--max_test 300";; *) mt="";; esac
  emit "$P/run_experiment.py --board $b --split window --win 0.10,0.25 --selectors Aout --imputers fa,kernel,knn,ens $mt --n_random 5 --tag _w10"
done
# 10. (experiment-repo#11, finding 1) reruns of every headline run of the common-cell boards with --tag _cc --save_draws 1 (arguments of suite.txt, identical records; src/ccrun.sh):
#     the run meta records the exact z-scale of every fold and the predictions of all 5 random draws are kept; read by analyze_commoncells.py via ccjob.sh
for n in mteb_eng_lofo mteb_eng_temporal mteb_wide_lofo mteb_wide_temporal olb_head6_lofo olb_head6_temporal olb2_head6_lofo olb2_head6_temporal olb_mmlu57_lofo olb_mmlu57_temporal \
         olb_all62_lofo olb_all62_temporal helm_lite_lofo olb2_sub_lofo olb2_sub_temporal bcb_complete_lofo bcb_complete_temporal bcb_instruct_lofo bcb_instruct_temporal; do
  emit "sh $SRC/ccrun.sh $n"
done
