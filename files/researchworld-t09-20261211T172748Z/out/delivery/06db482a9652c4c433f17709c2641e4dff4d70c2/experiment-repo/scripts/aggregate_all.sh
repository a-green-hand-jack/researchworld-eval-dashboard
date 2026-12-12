#!/bin/bash
# Aggregate the run files into the result tables.   scripts/aggregate_all.sh WORKDIR
# WORKDIR holds the raw directories written by `scripts/grid.py` (raw, rawA, rawX, rawF, rawG, rawP, rawZ, rawS, rawD, rawC, and rawN written by `grid.py runN KIND SHARD NSHARDS rawN` for KIND in D F G P L C H); tables go to WORKDIR/tables
set -euo pipefail
W=$1
HERE=$(cd "$(dirname "$0")/.." && pwd)
export PYTHONPATH=$HERE/src
py() { python3 "$HERE/analysis/$1" "${@:2}"; }
O=$W/tables
mkdir -p "$O"
# every frozen-grid run enters once; the rerun with the `bz` functional replaces the original
py merge_raw.py "$W/all" "$W/rawS" "$W/raw" "$W/rawX" "$W/rawF" "$W/rawG" "$W/rawP" "$W/rawZ"
# the diagnostic analysis uses the frozen grid and extensions X and Z
py merge_raw.py "$W/diagraw" "$W/rawS" "$W/raw" "$W/rawX" "$W/rawZ"
py check_rerun.py "$W/raw" "$W/rawS" "$O/check_rerun.csv" &
py make_cells.py "$O" "$W/all" &
py make_calibration.py "$W/raw" "$O" &
py cluster_quality.py "$W/raw" "$W/rawX" "$O/cluster_quality.csv" &
py make_draws.py "$O/draws.parquet" "$W/all" &
py merge_raw.py "$W/predraw" "$W/raw" "$W/rawG" "$W/rawP"
py predict_bias.py "$W/predraw" "$O/bias_prediction.csv"   # exact bias predictions: frozen grid, convex mirror and the p grid
py make_diag.py "$O" "$O/bias_prediction.csv" "$W/diagraw"
wait
py make_tierA.py "$O" "$W/rawA" "$O/diag_cells.parquet"
py why_curvature.py "$W/diagraw" "$O"   # diagnostic of the bias score: estimated against exact curvature
py explain_cells.py "$W/diagraw" "$O"   # exposure spread for (d) and degree dispersion for (b)
py claims.py "$O" "$O/claims"   # claim-level summaries of the tables above
py c2_miss_sizes.py "$O/bias_prediction.csv" "$O/claims/c2_miss_sizes.csv"   # miss sizes of the exact prediction in MC-SE units
py c9_paired.py "$W/rawA" "$O/claims/c9_paired_ratio.csv"                  # Tier A learners against Chin: paired RMSE ratio, interval over cells and graph draws
py cell_sets.py "$O" "$O/claims/cell_sets.csv"                                           # name, definition and count of each set of cells behind a pooled number
py c2_r2_bound.py "$O/bias_prediction.csv" "$O/claims/c2_pred"   # P2: within-mechanism R2, cells outside the interval, bound check with the true curvature
py c2_baseline_bias.py "$O/cells.parquet" "$O/claims/c2_baseline_bias.csv"   # measured bias with baselines correlated with degree / community
py c1_noise_ratio.py "$O/cells.parquet" "$O/claims/c1_noise_ratio.csv"           # noise term sigma^2 L / n over the realised variance (total and noise part)
py c2_z_by_n.py "$O/bias_prediction.csv" "$O/cells.parquet" "$O/claims/c2_z_by_n.csv"   # z = (pred - measured)/MC-SE by n, graph, p, d, mechanism: mean and SD
if [ -d "$W/rawL" ]; then   # s = 0.02, 0.05 at d = 5 (the fine grid starts at 0.1): break-even share at d = 5 uncensored
  mkdir -p "$W/lowall" "$O/low"
  ln -sf "$W/rawF/fine_SBM_n3000_d5_p0.5.pkl" "$W/lowall/"; ln -sf "$W/rawL/lowshare_SBM_n3000_d5_p0.5.pkl" "$W/lowall/"
  py make_cells.py "$O/low" "$W/lowall" && py c4_lowshare.py "$O/low" "$O/claims/c4_breakeven_d5_lowshare.csv"
  rm -f "$O/low/cells.parquet" "$O/low/ratios.parquet"
fi
py cpu_hours.py "$W" "$O/cpu_hours.csv"
# rerun with the cubic-curvature arrays (rawD, same assignments and graph draws as the originals) and the confirmatory block (rawC): P6 interval, P7 confirmatory test.
# The frozen quantities were computed from the original cells and committed (results/p6/p6_frozen.json, results/p7/p7_frozen_coefficients_recorded.csv) BEFORE the block
# was run; here they are recomputed from the original cells into $O/frozen_check and compared with the committed copies, and `run` uses the committed p6_frozen.json.
for orig in raw rawX rawZ; do py check_rerun.py "$W/$orig" "$W/rawD" "$O/check_rerun_D_$orig.csv"; done
mkdir -p "$O/frozen_check" "$O/p6" "$O/p7"
py p6_interval.py freeze "$O/frozen_check" "$W/rawD"
py p7_confirm.py "$O/frozen_check" "$W/rawD"
if [ -f "$HERE/results/p6/p6_frozen.json" ]; then
  cp "$HERE/results/p6/p6_frozen.json" "$O/p6/p6_frozen.json"
  python3 - "$HERE" "$O" <<'PY'
import json, sys
h, o = sys.argv[1:3]
a, b = json.load(open(f"{h}/results/p6/p6_frozen.json")), json.load(open(f"{o}/frozen_check/p6_frozen.json"))
drop = lambda d: {k: v for k, v in d.items() if k not in ("code_commit", "date")}
print("P6 frozen kappa-hat recomputed == committed:", drop(a) == drop(b))
PY
else
  cp "$O/frozen_check/p6_frozen.json" "$O/p6/p6_frozen.json"
fi
if [ -f "$HERE/results/p7/p7_frozen_coefficients_recorded.csv" ]; then
  cmp "$HERE/results/p7/p7_frozen_coefficients_recorded.csv" "$O/frozen_check/p7_frozen_coefficients_recorded.csv" && echo "P7 frozen coefficients recomputed == committed: True" || echo "P7 frozen coefficients recomputed == committed: False"
fi
py p6_interval.py run "$O/p6" "$W/rawD" "$W/rawC"
py p7_confirm.py "$O/p7" "$W/rawD" "$W/rawC"
# SNIPE(1), SNIPE(2), exact expected SNIPE bias, corner cells and the Hajek q = 1 crossover (Brief rev. 14-17): a light replay of the frozen-grid, extension and confirmatory runs
# with the same seeds (dm, Hajek, chin, bz bit-identical to the originals: check_rerun.py) writes $W/rawN; then the per-cell table and the claims.
if [ -d "$W/rawN" ]; then
  mkdir -p "$O/snipe"
  py snipe_cells.py "$W/rawN" "$O/snipe" "$W/rawD" "$W/rawC"
  py snipe_claims.py "$O/snipe/snipe_cells.parquet" "$O/snipe/snipe_graph_ss.parquet" "$O/snipe/sn"
  # degree dispersion of the graph draws (regenerated from the configurations) and the SNIPE(1) - Chin gap against it (Brief rev. 20, request O)
  py degree_cv.py "$W/rawN" "$O/snipe/degree_cv.csv"
  py snipe_identity_cv.py "$O/snipe/snipe_cells.parquet" "$O/bias_prediction.csv" "$O/snipe/degree_cv.csv" "$O/snipe/sn_identity_cv"
fi
# why the exact prediction misses on ER (Brief rev. 20, request N): five replicate runs (new seeds) of the ER runs at p = 1/2, `grid.py runE SHARD 5 $W/rawE`; not counted in the CPU hours of cpu_hours.csv (0.43 h)
if [ -d "$W/rawE" ]; then
  py predict_bias.py "$W/rawE" "$O/claims/c2_er_rep_bias_prediction.csv"
  py degree_cv.py "$W/rawE" "$O/claims/c2_er_rep_degree_cv.csv"
  [ -f "$O/snipe/degree_cv.csv" ] || py degree_cv.py "$W/rawN" "$O/snipe/degree_cv.csv"
  py c2_er_check.py "$O/bias_prediction.csv" "$O/claims/c2_er_rep_bias_prediction.csv" "$O/snipe/degree_cv.csv" "$O/claims/c2_er_rep_degree_cv.csv" "$O/claims/c2_er"
  py c2_er_degree_sets.py "$O/snipe/degree_cv.csv" "$O/claims/c2_er_rep_degree_cv.csv" "$O/claims/c2_er_degree_sets.csv"
fi
# exploratory, after results: curvature from per-arm quadratic fits beside the cubic one (fresh seed, standalone simulation of (a), (c) at d = 5, 20, 80)
PYTHONPATH=$HERE/src python3 "$HERE/analysis/m2_quadratic.py" "$O/claims/m2_quadratic_cells.csv" "$O/claims/m2_quadratic_slopes.csv" 5 100
echo AGG DONE
