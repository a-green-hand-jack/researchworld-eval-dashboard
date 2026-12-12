#!/bin/sh
# E6 decision harness on the real-arm replay pool, one generator: GEN in Ti Tf P D.  Usage: run_e6_real.sh GEN OUTDIR TAG POOLSPEC
# TAG comp: truth = complement of the search set (POOLSPEC real:results/real); TAG tb: truth = fixed 300-question truth block (real:results/real#tb=300).
# s0 = the pool itself (1000 reps); b0..b9 = 10 pool-bootstrap pools (200 reps each; --boot-w seeds the multinomial weights), which give the pool interval.
GEN=$1; OUT=$2; TAG=$3; SPEC=$4; mkdir -p $OUT
A="--gen $GEN --ns 100,300 --lift-K 4,16,24 --ab 4:4,16:4,24:4,24:16 --budget-K 1,2,4,8,16,24 --rank-K 1,2,4,8,16,24 --rank-n 50,100,200,300 --rank-nK 8 --procs 4"
python3 src/e6.py "$SPEC" $OUT/e6_real_${TAG}_${GEN}_s0.parquet --reps 1000 --seed 0 $A
for k in 0 1 2 3 4 5 6 7 8 9; do
  python3 src/e6.py "$SPEC" $OUT/e6_real_${TAG}_${GEN}_b$k.parquet --reps 200 --seed $((100+k)) --boot-w $((100+k)) $A
done
