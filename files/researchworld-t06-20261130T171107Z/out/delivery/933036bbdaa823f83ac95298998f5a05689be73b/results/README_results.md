# Result files (written by scripts/make_tables.py from results/raw and results/table_*.csv)

code commit (base of this build) cc9d682; seeds: SEED0=20261130 (main), 20261201 (paired); resamples: 200 bootstrap per board (noise arm), 100 split-half per board, 50 per board for k* spread

Status: FINAL: every stage of scripts/run_all.sh and scripts/run_mt_bracket.py completed; the files here are the numbers the paper reports.  Hypotheses: H1 (rho, calibration), H2 (design effect on c), H3 (same battles, different labeller) are
pre-specified in ANALYSIS_PLAN.md; everything listed in PLAN_CHANGES.md is post hoc/exploratory.  Uncertainty in all design comparisons covers within-dataset sampling only (one dataset per design, several seasons for sports).

| file | one row per | computed on |
|---|---|---|
| replicates.csv | board (replicate) x fact x arm x challenger (F1 = min over challengers, F3 = top item vs the challenger at pair_rank) | every board in results/raw/main_*_search.csv.gz; k_star = min(greedy, local search), an upper bound on the exact minimum; c = k*/(z sqrt(I)); B = k*/sqrt(I); rho = median over the board's top pairs of SE_cluster/SE_model |
| zgaps.csv | board x adjacent rank pair (1-2 .. 5-6) | z of the gap between consecutive ranks on the board's own fit; board-level controls (random removal, rigging, bootstrap flip probabilities) repeated on each row |
| calibration.csv.gz | board x top pair (bootstrap: 200 resamples) or board x split (100 half-splits) | p_flip_obs vs Phi(-z); `data` = observed or bt-twin (outcomes re-simulated from the fitted BT on the same cells) |
| calibration_summary.csv | design x se_kind x selection | probit slope (free intercept and slope, Phi(a + b(-z))) with board-level bootstrap CI; full-fit rows pool the 15 pairs among each board's top six items; split-half rows are the rank 1 vs rank 2 pair of half A, one trial per split |
| calibration_rank1_sensitivity.csv | design x se_kind x pair set | the same probit fit on all 15 pairs vs the 5 pairs that include rank 1 (written by scripts/calibration_rank1.py; no interval) |
| paired_labeller.csv, paired_labeller_contrasts.csv | board x labeller (identical battles); contrasts of log c, log k*, log z-gap | MT-Bench human vs GPT-4 (cluster-bootstrap pairs); Arena single-turn subset, human vs six LLM judges |
| design_effect.csv | contrast or coefficient | H2 matched contrasts, regression contrasts, margin +-log 1.5; the `verdict` is within-dataset |
| methods_table.csv | method x design | F1-min k* by arm, first-order prediction, random-removal control, rigging, bootstrap flip probabilities; BT aggregator only |
| validation_summary.csv | arm (and all) | counts of exact-value cases (tiny synthetic BT) where greedy, local search and the LP-relaxation lower estimate equal / fall below / exceed the exhaustive minimum (written by scripts/validation_summary.py) |
| paired_top1_baseline.csv | judge x setting | top-1 agreement of judge and human boards on identical Arena battles vs a noise baseline; top model of the unperturbed full-data fit for each board (written by scripts/paired_top1_baseline.py) |
| validation_synthetic.csv | synthetic instance x arm | greedy/local search vs exhaustive exact on tiny instances; greedy vs local search on larger BT-simulated boards |
| validation_coverage.csv | synthetic setting x pair type | coverage of the true score difference by the 95% Wald and bootstrap intervals on synthetic BT data (truth known) |
| aggregators.csv | board x aggregator x arm | appendix aggregator ablation (BT, BT without ties, win rate); F1-min greedy k*, k*/n, z from bootstrap SD, k*/first-order prediction |
| other_facts.csv | board x fact x arm | F2 (top-5 membership; min over 9 insider/outsider pairs, boards with >= 10 items) and F3 for adjacent pairs at ranks (r, r+1), r = 2..5: worst-case k* (greedy upper bound) |
| other_facts_noise.csv | board | F4: Kendall tau to the full-data ranking under 100 vote / cluster bootstrap refits; probability that the top-5 set changes |
| mt_bracket.csv | MT-Bench board x arm | F1 k*: upper bound (greedy/local search) and LP-relaxation lower estimate on the 6-model boards |
| datasets.csv | dataset x labeller | counts, tie rate, unit, sha256; rho_cell names the board type whose rho is shown (rho_top6_median: median over its boards of the board's median SE_cluster/SE_model over the 15 pairs among the top six items; rho_rank12_median: the same for the rank 1-2 pair only) |
