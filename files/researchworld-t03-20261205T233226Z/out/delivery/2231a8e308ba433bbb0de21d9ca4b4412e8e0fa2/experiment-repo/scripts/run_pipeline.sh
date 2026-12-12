#!/bin/bash
# Result files from the scored cells ($WORK/scores/*.npz) and the per-cell inputs. Run from the repo root, in this order (about 20 minutes on one core).
# Cells: pima, acs, german (4 models each) and the d axis german10, german14, german17 (4 models each; no margin-stratified set, no library runs).
set -e
cd "$(dirname "$0")/.."
MAIN=$(for d in pima acs german; do for m in lr rf gb mlp; do echo -n "${d}_$m "; done; done)   # E1b, E3: the twelve main cells (the d-axis cells enter summarize/daxis only)
python3 -I analysis/summarize.py                      # results/verdicts.csv, results/operating_points.csv
python3 -I analysis/export_tidy.py                    # setting_level.csv, operating_points_tidy.csv, model_level.csv (+ invariant checks)
python3 -I analysis/h1h2_summary.py                   # h1_*.csv, h2_*.csv (needs instance_level.py and nonadditivity.py outputs)
python3 -I analysis/lib_check.py                      # lib_check.csv
python3 -I analysis/e1b.py $MAIN                        # e1b_paired.csv, e1b_oppoint.csv
python3 -I analysis/e3.py $MAIN                        # e3_prediction.csv, e3_rate.csv
python3 -I analysis/e7_summary.py                     # e7_context_ratio.csv (merges the refit shards)
python3 -I analysis/export_instance.py                # instance_level.parquet
python3 -I analysis/daxis.py                          # daxis.csv
python3 -I analysis/export_fine.py                    # fine_grid_top1.npz (after scripts/fine_grid.py DATASET MODEL for the 12 main cells; see REPRODUCE.md)
python3 -I analysis/bigrun.py                         # bigrun_control.csv
python3 -I analysis/export_validity.py                # e0d.csv, validity_trees.json
python3 -I analysis/controls.py                       # controls.csv (leave-one-out and tau controls of H2/E4a)
python3 -I analysis/paper_numbers.py                  # numbers.json, numbers.md
