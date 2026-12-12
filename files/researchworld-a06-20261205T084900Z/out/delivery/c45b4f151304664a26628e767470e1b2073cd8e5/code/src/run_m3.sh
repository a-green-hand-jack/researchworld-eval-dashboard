#!/bin/sh
# E11 (second model, Qwen2.5-3B-Instruct): replay on results/real_m3 with the same grids as the 1.5B matrix (K_max = 24 per generator).
# Usage: run_m3.sh KIND SHARD NSHARDS   (run from the repository root; raw shards go to results/real_raw/, scratch, not delivered)
#   rs   : random-search replay with all reporting protocols, MC replications + pool bootstrap inside (grids/real_rs.json, 1000 reps)
#   pb   : paired pool bootstrap for the same grid (100 pools x 100 reps)
#   gcomp: gain over the untuned reference Z0, truth = complement of the search set (grids/real_gain.json, 1000 reps, paired pool bootstrap)
#   gtb  : same, truth = fixed 300-question block ("real:results/real_m3#tb=300")
K=$1; S=$2; M=$3; O=results/real_raw
case $K in
  rs)    python3 src/run_grid.py real:results/real_m3 $O/m3_rs_sh$S grids/real_rs.json --reps 1000 --boot 60 --boot-reps 10 --boot-protocols --seed 1 --procs 4 --shard $S/$M ;;
  pb)    python3 src/run_grid.py real:results/real_m3 $O/m3_pb_sh$S grids/real_rs.json --reps 0 --boot 100 --boot-reps 100 --boot-paired --seed 2 --procs 4 --shard $S/$M ;;
  gcomp) python3 src/run_grid.py real:results/real_m3 $O/m3_gcomp_sh$S grids/real_gain.json --reps 1000 --boot 100 --boot-reps 100 --boot-paired --seed 1 --procs 4 --shard $S/$M ;;
  gtb)   python3 src/run_grid.py "real:results/real_m3#tb=300" $O/m3_gtb_sh$S grids/real_gain.json --reps 1000 --boot 100 --boot-reps 100 --boot-paired --seed 1 --procs 4 --shard $S/$M ;;
esac
