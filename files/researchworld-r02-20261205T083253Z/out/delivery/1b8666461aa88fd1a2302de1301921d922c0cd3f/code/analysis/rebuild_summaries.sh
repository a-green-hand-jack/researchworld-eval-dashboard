#!/bin/bash
# Rebuild every summary and claim table from the stored per-replicate results (results/synth, results/size, results/real, results/bridge, ...). Minutes, not hours.
set -e
python3 code/analysis/synth_summary.py                                   # results/summary_{cov,slice,gap}.csv
python3 code/analysis/c2_summary.py                                      # results/summary_size*.csv
python3 code/analysis/real_summary.py $(ls results/real/*_cfg.json results/bridge/*_cfg.json | sed 's/_cfg.json//')   # results/real_{gap,slices}_<name>.csv
python3 code/analysis/eps_summary.py                                     # results/eps_sensitivity_*.csv
python3 code/analysis/boundary_reach.py                                  # results/boundary_reach.csv (redraws the synthetic replicates; ~1 min per cell)
python3 code/analysis/make_claim_tables.py                               # results/claims/*.csv
python3 code/analysis/kappa_curves.py                                    # results/claims/C1_kappa_{curves,pattern}.csv
python3 code/analysis/c2_flips.py                                        # results/claims/C2_flip_counts.csv, C2_ess_filter_rows.csv
python3 code/analysis/c2_close_pairs.py                                  # results/claims/C2_close_*.csv
python3 code/analysis/p3_spread.py                                       # results/claims/P3_spread.csv, P3_outcomes.csv (~6 min)
python3 code/analysis/p3_posthoc.py                                      # results/claims/P3_posthoc_abs_spread.csv (~4 min)
python3 code/analysis/p3_abs.py                                         # results/claims/P3_abs.csv, P3_abs_outcomes.csv (needs results/size/P3R_*.parquet from code/experiments/run_p3r_all.sh)
python3 code/analysis/c2_reach.py                                        # results/claims/C2_reach_*.csv (boundary reach vs measure disagreement)
python3 code/analysis/make_c6.py                                         # results/claims/C6_decision_map.csv
python3 code/analysis/make_manifest.py                                   # results/MANIFEST.{md,json}
