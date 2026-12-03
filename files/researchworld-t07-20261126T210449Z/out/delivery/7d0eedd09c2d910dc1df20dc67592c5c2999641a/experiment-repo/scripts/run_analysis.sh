#!/bin/sh
# From raw estimate tables to the released result files (see README for the individual steps).
# RAW: directory of the raw tables (default results/raw); OUTSUB: sub-directory tag for derived outputs (default empty).
set -e
cd "$(dirname "$0")/../src"
R=../results
RAW=${RAW:-$R/raw}
python3 -u -m bp.cells $RAW $R/cells
python3 -u -m bp.cells $RAW $R/cells_abl abl_
mkdir -p $R/tables
python3 -u -m bp.analyze_primary $R/cells $R/tables
python3 -u -m bp.analyze_account $R/cells $RAW $R/tables
mkdir -p $R/tables/nd
python3 -u -m bp.analyze_account $R/cells $RAW $R/tables/nd nd
python3 -u -m bp.analyze_nested $RAW $R/tables
python3 -u -m bp.analyze_pairs $RAW $R/tables
python3 -u -m bp.analyze_pairs_mdd $R/tables
python3 -u -m bp.analyze_ablation $R/cells_abl $R/tables/ablation_grid.csv
python3 -u -m bp.analyze_ablation $R/cells_abl $R/tables/nd/ablation_grid.csv nd
python3 -u -m bp.analyze_mechanism $R/cells $RAW $R/tables
python3 -u -m bp.analyze_k2org $R/cells $RAW $R/tables
# post hoc checks of the margin claim (story-repo#8, PREREG Amendment 6)
python3 -u -m bp.analyze_margin_matched $RAW $R/cells $R/tables
python3 -u -m bp.analyze_rho2_unique $RAW $R/cells $R/tables
# Tier 2 (post hoc, labelled): Neyman-type allocation; raw tables from scripts/run_neyman.sh (results/raw_ney), skipped if absent
if [ -d $R/raw_ney ]; then
  mkdir -p $R/cells_ney $R/tables/nd
  python3 -u -m bp.cells $R/raw_ney $R/cells_ney ney_
  python3 -u -m bp.analyze_ablation $R/cells_ney $R/tables/ney_grid.csv
  python3 -u -m bp.analyze_ablation $R/cells_ney $R/tables/nd/ney_grid.csv nd
fi
python3 -u -m bp.build_release $RAW $R/cells $R/tables $R/release
echo ANALYSIS DONE
