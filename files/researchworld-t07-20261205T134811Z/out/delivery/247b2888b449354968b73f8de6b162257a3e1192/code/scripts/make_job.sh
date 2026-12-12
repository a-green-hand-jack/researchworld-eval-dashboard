#!/bin/sh
# make_job.sh JOBDIR BENCH...   : self-contained job directory (code + the data files of the given benchmarks)
J=$1; shift; rm -rf $J; mkdir -p $J/data/raw $J/results/raw
cp -r code/fewitems code/scripts $J/
for b in "$@"; do cp /hutian/data/raw/scores_$b.jbl $J/data/raw/; cp /hutian/data/raw/models_$b.jbl $J/data/raw/ 2>/dev/null; done
