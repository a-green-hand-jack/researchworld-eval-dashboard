#!/bin/bash
# usage: scripts/run_fourterm.sh OUTROOT MATRIX RANK [extra args]   -> OUTROOT/<matrix with : replaced by _>/fold_*.pkl   (resumable; post hoc analysis of experiment-repo#5)
set -e
ROOT=$1; M=$2; R=$3; shift 3
python3 -W ignore -m src.fourterm --matrix "$M" --rank $R --out "$ROOT/${M//:/_}" --reps 10 "$@"
