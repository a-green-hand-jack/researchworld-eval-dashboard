#!/bin/bash
# Theory checks: synthetic factor-model worlds (4 parallel seeds x 5 trials), adaptivity check, real-matrix k-curve check.
cd "$(dirname "$0")/.."
mkdir -p results/theory results/logs
job() { n=$1; l=$2; shift 2
  ht-resource run local-compute --cpus 1 --memory 4000 --note "$n" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $* > results/logs/$l.log 2>&1" > /dev/null; }
for sd in 0 1 2 3; do job "synth-$sd" "synth-$sd" python3 -u code/synth_theory.py results/theory/synth_seed$sd.csv --trials 5 --seed $sd; done
job "adaptive" "adaptive" python3 -u code/synth_adaptive.py results/theory/adaptive.csv
for s in mteb_eng2 mteb_dense mteb_deu mteb_fra mteb_nld mteb_rus mteb_indic helm_lite oll; do
  job "th-$s" "theory-$s" python3 -u code/theory_real.py $s results/theory/real_$s.csv
done
