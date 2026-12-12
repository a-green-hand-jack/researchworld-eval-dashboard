#!/bin/bash
# usage: run_all.sh <cmdlist> <parallel>   runs the cell chunks listed in <cmdlist>, skipping chunks whose output exists (resumable)
ROOT=$(cd "$(dirname "$0")/.." && pwd)
RES=${CALPPI_RESULTS:-$( [ -d "$ROOT/results" ] && echo "$ROOT/results" || echo "$ROOT/../../results" )}
export CELLS=${CELLS:-$RES/cells}
mkdir -p "$CELLS"
export ROOT
run1() { src=$1; n=$2; N=$3; reps=$4; what=$5; seed=$6; r0=$7
  f=$CELLS/${src}_n${n}_N${N}_${what}_s${seed}_r${r0}.npz
  [ -f "$f" ] || { python3 "$ROOT/experiments/run_cell.py" $src $n $N $reps $what $seed $r0 >/dev/null 2>>$CELLS/errors.log && echo "DONE $src $n $N $r0" ; } ; }
export -f run1
cat "$1" | xargs -P $2 -L 1 bash -c 'run1 $0 $1 $2 $3 $4 $5 $6'
