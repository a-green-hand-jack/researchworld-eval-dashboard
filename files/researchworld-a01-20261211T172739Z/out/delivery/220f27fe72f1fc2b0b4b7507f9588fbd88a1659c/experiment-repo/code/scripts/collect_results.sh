#!/bin/sh
# Copy the analysis outputs from the working directory RES into the delivered tree: tables -> results/, raw solver output -> results/raw/.
# usage: sh code/scripts/collect_results.sh RES
RES=${1:?usage: collect_results.sh RES}; HERE=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p $HERE/results $HERE/results/raw
for d in alloc breadth c5 calib cases granularity headline leader naive summ variants verdicts; do
  [ -d $RES/$d ] && rsync -a --exclude '*.pyc' $RES/$d/ $HERE/results/$d/
done
for f in helm_grid_borda.csv latent_sim.csv msweep_helm.csv msweep_helm_120.csv robust_score_oll.csv spillover_oll.csv oll_nq.json trim_check.json; do
  [ -f $RES/$f ] && cp $RES/$f $HERE/results/
done
rsync -a $RES/*.jsonl $RES/*.npz $HERE/results/raw/
for d in c8 rankcap rerun; do [ -d $RES/$d ] && rsync -a $RES/$d/ $HERE/results/raw/$d/; done
