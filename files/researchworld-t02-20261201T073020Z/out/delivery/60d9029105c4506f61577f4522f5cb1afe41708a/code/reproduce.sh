#!/usr/bin/env bash
# Regenerates every table and claim test from the per-batch result files (results/<sweep>/*.npz). Sweeps themselves are run with
#   python -m grok.sweep manifests/<name>.jsonl results/<dir> --shard i/N      (see results/README.md for runtimes)
# usage: bash reproduce.sh [REPS]   (REPS = bootstrap repetitions for the primary analyses, default 1000; robustness arms use REPS/3)
set -euo pipefail
# Raw sweep files: RAW=results (experiment-repo layout: results/<sweep>/*.npz) or ../results/raw (paper-repo layout, chosen automatically when there is no results/ next to this script; override with RAW=). Tables go to $T (default tables/ next to this script; it never overwrites the delivered results/). (c0 is looked up in $RAW/c0, $RAW/c0/raw, $RAW/../c0/raw)
cd "$(dirname "$0")"   # run from code/ whatever the caller's directory
if [ -z "${RAW:-}" ]; then if [ -d results ]; then RAW=results; else RAW=../results/raw; fi; fi   # experiment-repo vs paper-repo layout
REPS=${1:-1000}; RR=$((REPS/3)); T=${T:-tables}; C=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
sp() { for s in "$@"; do for d in $RAW/$s $RAW/$s/raw $RAW/../$s/raw; do if ls $d/*.npz > /dev/null 2>&1; then printf "%s:%s " $s $d; break; fi; done; done; }
python -m analysis.export $T $(sp pilot1 pilot2 main1 tier1b tier1c c11 c0)
arm() { # name  real-phases  rand-phases  p  param  [extra args]
  local n=$1 re=$2 ra=$3 p=$4 pa=$5; shift 5
  for crit in 95 99 loss 95t3 95t30; do
    local out=$T/$n; local r=$REPS; [ $crit != 95 ] && { out=$T/$n/robust_crit_$crit; r=$RR; }
    python -m analysis.pass1 --runs $T/runs.csv --real $re --rand $ra --p $p --param $pa --out $out --reps $r --commit $C --crit $crit "$@" > /dev/null
    python -m analysis.boundaries --runs $T/runs.csv --real $re --p $p --param $pa --out $out --reps $r --crit $crit ${EXTRA_B:-} > /dev/null
  done
}
arm std53 main1 main1 53 standard
arm p43 tier1b,tier1c tier1b 43 standard
EXTRA_B="--extra-real main1:standard:32" arm ws tier1b,tier1c tier1b 53 width-stable --extra-real main1:standard:32 --extra-rand main1:standard:32
# v1 P1/P2 on the pass-1 seeds only (the frozen test on the frozen seed set); the all-seed analysis is std53/
python -m analysis.pass1 --runs $T/runs.csv --real main1 --rand main1 --p 53 --param standard --out $T/std53_pass1 --reps $REPS --commit $C --real-seeds 3000,3001,3002,3003,3004,3005 > /dev/null
python -m analysis.claims_v2b --runs $T/runs.csv --out $T/claims --reps $REPS
python -m analysis.claims_v2c --runs $T/runs.csv --out $T/claims --reps $REPS --pred_wd -0.265
# post-hoc / exploratory additions on request (issues #8-#10); the C8 verdict applies the frozen v2b rule
for o in c8_position delta_ws_std c11_decomp; do python -m analysis.requests_rev21 --runs $T/runs.csv --out $T/claims --reps $REPS --only $o > /dev/null; done
for o in contrast delta32 power; do python -m analysis.requests_rev21b --runs $T/runs.csv --out $T/claims --reps $REPS --only $o > /dev/null; done
# C11 t_train99 exponents on the 20-step evaluation grid: interval-censored bounds; with the 2-step rerun of the same cells (results/c11fine) when present (#12)
if [ -n "$(sp c11fine)" ]; then
  python -m analysis.export $T/c11fine $(sp c11fine)
  python -m analysis.c11_time_exponents --runs $T/runs.csv --fine $T/c11fine/runs.csv --out $T/claims --reps $REPS > /dev/null
else
  python -m analysis.c11_time_exponents --runs $T/runs.csv --out $T/claims --reps $REPS > /dev/null
fi
# one invocation per arm (each starts its own random stream, seed 0; this is how the delivered v1_verdicts_<arm>.json were made)
for o in std53_pass1 std53_all p43 ws; do python -m analysis.v1_verdicts --runs $T/runs.csv --out $T/claims --reps $REPS --only $o > /dev/null; done
python -m analysis.c0_table $T/runs.csv $T/c0_runs.csv
python -m analysis.write_readme $T $C
