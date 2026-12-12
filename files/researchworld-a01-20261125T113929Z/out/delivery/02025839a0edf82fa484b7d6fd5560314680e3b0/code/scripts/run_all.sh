#!/usr/bin/env bash
# Full pipeline: fetch data -> solver grids -> post-processing -> release tables.  Usage: scripts/run_all.sh [fetch|grids|post|all]
# Every long command is independent per shard; run the shard lines in parallel if CPUs allow (they write separate files).
set -euo pipefail
cd "$(dirname "$0")/.."
export LB_DATA="${LB_DATA:-data}"
STEP="${1:-all}"
# `reduced`: the same pipeline without the ordinal rules (Borda, Copeland: 96% of the compute), about 4 CPU-hours; every verdict of H1-H4 and H6b is unchanged
# (the scorecard rows that need Borda/Copeland are absent). See REPRODUCE.md section 6.
ORD=""
if [[ $STEP == reduced ]]; then ORD="--no-ordinal"; fi
SENS="--ntop 40 --nrand 20 --gammas 1,2,4 --ranks 1 --no-ordinal"

if [[ $STEP == fetch || $STEP == all || $STEP == reduced ]]; then
  python3 scripts/fetch_data.py "$LB_DATA"
  python3 scripts/parse_oll_results.py "$LB_DATA/oll_results" "$LB_DATA/oll_results_parsed.parquet"
  python3 scripts/check_closed_forms.py
  python3 tests/test_ordinal_bruteforce.py
fi
if [[ $STEP == grids || $STEP == all || $STEP == reduced ]]; then
  # main grids (OLL: 100 top + 100 random targets, 4 shards; HELM: all 79 models).
  # A job that is killed (or stopped by --time-budget SECONDS) is continued with the same command plus: --resume --shard-base K
  # (K a fresh shard number, e.g. 10, 11, ...; start all continuation shards of one wave together, a resumed shard reads the finished targets once at start).
  # The post-processing scripts drop grid cells computed twice.
  for s in 0 1 2 3; do python3 -u scripts/run_arena.py oll $s 4 --tag main $ORD; done
  python3 -u scripts/run_arena.py helm 0 1 --tag main $ORD
  python3 -u scripts/run_arena.py contents 0 1 --tag main --ntop 60 --nrand 40 --spaces score $ORD   # n=6 validation on the contents columns
  # sensitivity: sigma definition, ceiling, top-N
  for b in oll helm; do
    python3 -u scripts/run_arena.py $b 0 1 --tag sens_iqr --sigma iqr $SENS
    python3 -u scripts/run_arena.py $b 0 1 --tag sens_raw --sigma raw $SENS
    python3 -u scripts/run_arena.py $b 0 1 --tag sens_n20 --topN 20 $SENS
    python3 -u scripts/run_arena.py $b 0 1 --tag sens_cb --ceiling b $SENS
  done
  python3 -u scripts/run_arena.py oll 0 1 --tag sens_n100 --topN 100 $SENS
  python3 -u scripts/run_arena.py oll 0 1 --tag sens_cc --ceiling c $SENS
  # Borda and Copeland under the same conditions (rank 1, gamma 1,2,4, top-40 targets, score space); not in the reduced mode
  if [[ -z $ORD ]]; then
    SO="--ntop 40 --nrand 0 --gammas 1,2,4 --ranks 1 --spaces score --only-ordinal"
    for b in oll helm; do
      python3 -u scripts/run_arena.py $b 0 1 --tag sensord_iqr --sigma iqr $SO
      python3 -u scripts/run_arena.py $b 0 1 --tag sensord_raw --sigma raw $SO
      python3 -u scripts/run_arena.py $b 0 1 --tag sensord_n20 --topN 20 $SO
      python3 -u scripts/run_arena.py $b 0 1 --tag sensord_cb --ceiling b $SO
    done
    python3 -u scripts/run_arena.py oll 0 1 --tag sensord_n100 --topN 100 $SO
    python3 -u scripts/run_arena.py oll 0 1 --tag sensord_cc --ceiling c $SO
  fi
  # matched-rank control (post hoc): each rule priced on the models ranked 2..100 by its own ranking, gamma 1,2,4, both spaces
  for s in 0 1 2 3; do python3 -u scripts/run_matched.py oll $s 4 --tag matched $ORD; done; python3 -u scripts/run_matched.py helm 0 1 --tag matched $ORD
  # re-solve quantile rows whose first verification failed (see PREREG.md change log)
  python3 analysis/recompute_quantile.py main; python3 analysis/recompute_quantile.py matched
  # tighten the non-convex rows (p=2 power mean, logit-space means) with the budget-grid DP (keeps the cheaper verified solution)
  for t in main; do for b in oll helm contents; do python3 analysis/refine_nonconvex.py $t $b; done; done
  for b in oll helm; do python3 analysis/refine_nonconvex.py matched $b; done
  for t in sens_cb sens_iqr sens_n20 sens_raw; do for b in oll helm; do python3 analysis/refine_nonconvex.py $t $b; done; done
  python3 analysis/refine_nonconvex.py sens_cc oll; python3 analysis/refine_nonconvex.py sens_n100 oll
  python3 analysis/refine_nonconvex.py crowd_base_only oll; python3 analysis/refine_nonconvex.py crowd_no_merge oll
  # H5 spillover (cardinal stage, then ordinal stage which reads the main grid), naive baselines, crowded top
  for s in 0 1 2; do python3 -u scripts/run_spillover.py $s 3 --ntop 30; done
  if [[ -z $ORD ]]; then for s in 0 1 2; do python3 -u scripts/run_spillover.py $s 3 --ntop 30 --stage ord; done; fi
  if [[ -z $ORD ]]; then
    for s in 0 1 2 3 4 5; do python3 -u scripts/naive_attacks.py oll 40 $s 6; done; for s in 0 1; do python3 -u scripts/naive_attacks.py helm 30 $s 2; done
  else
    NO_ORDINAL=1 python3 -u scripts/naive_attacks.py oll 6 0 1; NO_ORDINAL=1 python3 -u scripts/naive_attacks.py helm 6 0 1   # reduced: 6 targets per board, cardinal rules only
  fi
  for sub in no_merge base_only; do python3 -u scripts/run_crowded.py $sub 30; done
fi
if [[ $STEP == post || $STEP == all || $STEP == reduced ]]; then
  for a in h1_h4 h2 h3 h6; do python3 analysis/$a.py main; done
  python3 analysis/h5.py; python3 analysis/noise.py; python3 analysis/sens.py; python3 analysis/gain_scale.py
  python3 analysis/h2_release.py; python3 analysis/flip_share.py; python3 analysis/density_release.py; python3 analysis/conditions.py; python3 analysis/release.py
  python3 analysis/rule_ranks.py; python3 analysis/rule_stability.py; python3 analysis/matched_rank.py; python3 analysis/rule_pairwise.py
  python3 analysis/solver_gaps.py; python3 analysis/scorecard.py; python3 analysis/runtimes.py; scripts/bound_robustness.sh
fi
