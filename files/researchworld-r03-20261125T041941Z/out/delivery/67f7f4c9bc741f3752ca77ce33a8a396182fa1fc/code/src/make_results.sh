#!/bin/sh
# Analysis chain: results/raw (from src/run_all.sh) -> results/tables, results/theory, results/figtab.  Run from the repository root.
# Bootstrap: family-cluster, B = 2000 (skill/contrasts/protocol gap), 1000 (stopping, conditions, theory overlay), 300 (decision metrics).
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
S="$(dirname "$0")"
python3 $S/analyze_structure.py                  # E1: CV rank curves, parallel analysis, r_eff, sigma spread
python3 $S/analyze_structure_null.py             # E1: permutation null of the CV curve
python3 $S/floor_same.py                         # same-target floor records (from run_floor cells + Aout masks)
python3 $S/analyze.py --B 2000                   # E2-E4: skill, contrasts, protocol gap
python3 $S/analyze_decision.py --glob "results/raw/*__z.preds.npz"                   # decision metrics from saved predictions
for a in 0.1 0.2 0.3; do python3 $S/analyze_stopping.py --alpha $a; done   # E6
for a in 0.1 0.2 0.3; do python3 $S/analyze_stopping_shift.py --alpha $a --B 300 --tag _a$(python3 -c "print(int($a*100))"); done   # E6b: stopping under shift
python3 $S/summarize_stopping_shift.py           # declared criterion (coverage >= nominal - 0.05 at >= 75% of tolerances)
python3 $S/analyze_needed_k.py --B 1000          # needed-k table (needs the shift tables)
python3 $S/analyze_rho.py                        # E9: rho vs fitted rank (runs *_rho<r>)
python3 $S/synth_rho.py 6                        # E9: synthetic decaying-spectrum check
python3 $S/analyze_two_scale.py --B 500          # H1': spectrum decay vs tail slope, knee vs r_eff
python3 $S/time_selectors.py                     # selection cost per selector
python3 $S/analyze_theory_real.py                # E5 real-board overlay
python3 $S/analyze_conditions.py --B 1000        # E7
python3 $S/analyze_rank_sweep.py                 # fixed-rank robustness
python3 $S/analyze_e1b.py                        # E1b: subject-vs-benchmark leakage check on the OLB boards
python3 $S/theory_check.py results/theory        # T1-T5 (Brief's statements)
python3 $S/theory_check.py results/theory T5c
python3 $S/theory_paper.py                       # P1-P4 (paper statements) and Fig-4 CSVs
python3 $S/analyze_validity.py                   # Tab 2
python3 $S/export_figtab.py                      # tidy CSVs for the figure generators
python3 $S/summarize_h2.py                        # H2 transfer + E8 contrasts (from figtab/contrasts_all.csv)
python3 $S/summarize_paper_stopping.py              # compact stopping table for the paper (figtab/stopping_rules*.csv)
python3 $S/synth_drift.py                           # Brief rev. 4 item 1a: drift floor, synthetic (theory/P6_drift_synthetic.csv)
python3 $S/analyze_drift.py                         # item 1b: drift floor on the real boards (tables/drift_floor*.csv, drift_tau_bench.csv)
python3 $S/analyze_h2pp.py --B 2000                 # item 2: design vs greedy_reg vs greedy_raw vs random as N/M grows (needs runs *_H2M<m>, *_H2raw<m>)
python3 $S/analyze_snr.py                           # item 4: SNR vs crossover width (needs runs *_snr<c>)
sh $S/driftdesignjob.sh                             # item 5: Aout_drift runs; then
python3 $S/analyze_drift_design.py --B 2000         #   tables/drift_design.csv
sh $S/hljob.sh                                      # Brief rev. 5 H6: recency-weighted fa / kernel / knn / ens (runs *_hl10/25/50), then
sh $S/hlmeanjob.sh                                  #   ablation: weighted column means only (runs *_hlm10/25/50); the conformal rerun per h:
#   python3 $S/analyze_stopping_shift.py --alpha 0.2 --B 300 --hl 10|25|50 --tag _hl10|25|50   (tables/stopping_shift_hl*.csv)
python3 $S/analyze_hl.py --B 2000                   #   tables/hl.csv (skill, paired contrast vs unweighted, rho by h)
python3 $S/summarize_hl_stopping.py                 #   tables/hl_stopping*.csv (pass_stop / pass_reach on B1)
cp results/tables/hl.csv results/tables/hl_stopping.csv results/tables/hl_stopping_verdict.csv results/figtab/
# experiment-repo#11 finding 1: design vs random / greedy_reg / practitioner on common target cells
for b in mteb_eng mteb_wide olb_head6 olb2_head6 olb_all62 olb_mmlu57 olb2_sub helm_lite bcb_complete bcb_instruct; do sh $S/ccjob.sh $b; done   # tables/commoncells_<board>.csv (the OLB boards need the `_cc` reruns, below)
python3 $S/analyze_partition.py --B 2000            #   tables/partition.csv: fixed-target (partition) protocol, part_seeds averaged
python3 $S/summarize_target_confound.py             #   tables/commoncells.csv, tables/target_confound.csv: own-target gap vs common-cell gap vs partition gap
python3 $S/summarize_window_confirmation.py         # finding 4: held-out blocks (OLB boards, B3) of the window-calibrated stopping rule -> tables/window_confirmation.csv
