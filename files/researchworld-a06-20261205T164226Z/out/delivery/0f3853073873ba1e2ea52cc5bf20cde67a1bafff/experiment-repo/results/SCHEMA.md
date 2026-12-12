# Result-data schema (delivered tidy files; one row per cell x protocol unless stated)

All files are CSV in `results/` (the large ones gzip-compressed, `*.csv.gz`, read as is by `pandas.read_csv`; the repository rejects plain CSV over 20 MiB) (per-replicate parquet in `results/replicates/` where size allows, otherwise attached to a release of this repo).
Accuracies are fractions in [0,1] (multiply by 100 for points). R = number of replicates in the cell (`n_reps`).

## `cells_<arm>.csv.gz`  (arm = synth | realA | realB)  — protocol validity and gap, E1/E4/E6/E7/E8
| column | meaning |
|---|---|
| arm, pool | `synth` / `real`; pool generator (`A` grid, `B` LLM-proposed, `synth:<struct>/<tau>/<base>/<poolseed>`) |
| model | `Qwen2.5-1.5B-Instruct` (real) or `-` |
| search_proc | `random`, `sh` (successive halving), `adaptive` (proposal conditioned on the current best) |
| adaptive | True if the evaluated set depends on search outcomes (`sh`, `adaptive`) |
| n | number of search questions used (total questions consumed by the report: the same n for every protocol, holdout and cross-fit included) |
| K | number of configs evaluated |
| protocol | naive, holdout (70% select / 30% report), crossfit (5-fold), bonferroni, maxt, akm_cond, akm_hybrid, eb, ladder, tt |
| kind | `post` (post-processing of the one trace / one winner) or `redesign` (changes what is searched; holdout, crossfit) — never rank across kinds |
| n_search_used | questions the *selection* used (n, or 0.7 n for holdout, 0.8 n per fold for crossfit) |
| n_reps, seed | replicates per cell, base seed of the cell |
| alpha | nominal 1 - coverage level (0.10 -> 90%) |
| target | `theta of deployed config on truth items T` (given the search outcome); the unconditional expectation is the mean over replicates |
| truth_m, truth_se | size of the truth set T and its SE (0.5/sqrt(m)); synthetic: 20,000 items |
| bias, bias_lo, bias_hi | mean(point - target); 95% normal CI over replicates (replicates within one finite universe are positively dependent: CI is descriptive) |
| rmse | sqrt(mean (point - target)^2) |
| coverage_nominal, coverage2, cov2_lo, cov2_hi | achieved two-sided coverage; Wilson 95% interval for the MC error (binomial, ignores replicate dependence) |
| coverage1, cov1_lo, cov1_hi | one-sided lower-bound coverage |
| width_mean | mean two-sided interval width |
| deployed_theta | mean target of the config that protocol deploys (holdout deploys a worse config) |
| gap_mean, gap_lo, gap_hi | naive reported minus target (E1): mean and 95% normal CI over replicates |
| spread_sd | SD of true accuracy (on T) over the evaluated configs; K_eff, tau_hat, se_sel: trace-only diagnostics (means) |
| mean_acc | mean true accuracy over the evaluated configs |

## `predictors_<arm>.csv` (E2/E3): one row per cell (pool, search_proc, n, K): `gap` (mean naive gap over replicates, fraction of accuracy), `gap_se`, `n_reps`, `pred_iid`, `pred_keff`, `pred_kspread`, `pred_tt` (all four are predictions of `gap`, in the same fraction units; `pred_tt` is empty for `sh`), `K_eff`, `tau_hat`, `se_sel`, `spread_true`. `search_proc` is kept (`random`, `sh`, `adaptive`). **Post hoc columns appended at the end (DESIGN section 16, chosen after the real-arm result):** `Keff_ic` (mean over replicates of the participation ratio of the correlation of double-centred residuals: config mean and item mean over the evaluated configs removed), `se_idio_sel` (mean SE of the selected config without the error component shared by all configs), `pred_keff_ic` (K_eff law with `Keff_ic`, same SE), `pred_keff_ic_idio` (K_eff law with `Keff_ic` and `se_idio_sel`). `K_eff` is the delivered trace quantity (residuals about each config's own mean; shared item difficulty counts as redundancy). For `proc = sh` all trace predictors coincide with the iid law.
## `pred_err_<arm>.csv` (E3, Table 1): one row per (`subset`, `matched_with_tt`, `predictor`): `cells`, `mae` = mean |pred - gap| over the cells of the subset (fraction of accuracy), `mae_lo/mae_hi` = percentile bootstrap over cells (the cell is the resampled unit), and for the two competitors `mae_minus_keff` = mean(|err_competitor| - |err_keff|) with `diff_lo/diff_hi` (paired bootstrap over cells; CI excluding 0 above = K_eff law better) and `keff_wins_share`. `subset` values: `all`, `struct=<pool structure>` (the held-out-pool view: the predictors have no fitted parameter, so every subset is out of sample), `proc=<search_proc>`, `K>=8`; real arm: `pool=A|B|C`. `matched_with_tt=True` restricts to the cells where `pred_tt` exists and is the only comparison that includes `pred_tt`.

## `conclusions_<arm>.csv.gz` (E5): `comparison` (tuned_vs_untuned, tuned_small_vs_untuned, unequal_budget, optimizer_sh_vs_random, optimizer_adaptive_vs_random), `design` (independent draws = primary; shared S = sensitivity), n, K_small, K_big, `report` (naive | holdout30), `delta`, rates `sign_flip`, `claim_rate`, `false_claim`, `false_given_claim`, `survive_share` each with Wilson `*_lo/*_hi`, `rule` (decision rule text), n_reps.

## `pilot_descriptives.csv` (E0): per pool: n configs, mean accuracy, SD of accuracy across configs, mean item-error correlation, K_eff, accuracy range, tokens/s.

## `controls.json` (E4 controls): `positive`: independent Bernoulli(p) configs with known truth p, rows (K, n, p, `n_reps`, gap_mean, gap_se, gaussian_prediction = SE * E[max of K iid N(0,1)], an approximation, not an exact value: gap_mean / gaussian_prediction lies in 0.973-1.033 over the 12 rows (largest at K=128, n=50: 1.033 = 11.7 MC SEs; K=32, n=50: 1.026 = 6.3 SEs), 6 of 12 rows are beyond 2.5 MC SEs, all of them above the prediction (binomial skew and the k/n lattice); read the positive control as agreement within 3.3 %, not within MC error); `null_pool`: all configs of equal true accuracy, rows (protocol, K, bias, cov2, cov1, `n_reps`); coverage is of the deployed config's accuracy on T. Note: the AKM median-unbiased point estimate has a heavy lower tail (mean error -2 to -3 pts at K=32 in the null pool, median ~0): do not read its `bias` as the bias of a mean-unbiased estimator.

## `pilot_descriptives.csv` (E0), one row per pool and prefix group: `pool` (A grid / B LLM-proposed / A_demo1, A_demo2), `n_configs`, `n_items`, `mean_acc`, `sd_acc` (SD over configs of accuracy on the n_items), `sd_noise` (paired-noise SD of one config's accuracy, from item residuals), `sd_true_est` (sqrt(max(sd_acc^2 - sd_noise^2, 0)): estimate of the true spread), `split_half_r` (mean over 300 random item splits of the correlation of config accuracies between halves), `acc_min`, `acc_max`, `mean_item_residual_corr`, `K_eff`, `tokens_per_s`. The full-matrix version of the same table is `matrix_descriptives.csv` with the same columns.

## `dspy_runs.csv` (E9, one row per optimizer run): `run_id`, `optimizer` (BootstrapFewShotWithRandomSearch | MIPROv2), `seed`, `model`, `n` (search items), `K` (programs scored on all search items, from the trace), `reported` (the winner's score on the search items), `untuned_search` (default program, same items), `truth` (the winner's accuracy on T), `untuned_truth`, `truth_m`, `truth_se`, `gap` (= reported - truth), `reported_improvement`, `true_improvement`, `trace_maxt_lo1`, `trace_akm_lo1` (one-sided 90% lower bounds from the logged trace; empty when the trace is partial), `sim_gap_mean`, `sim_gap_lo`, `sim_gap_hi` (matched response-matrix simulation: mean and 2.5/97.5 percentiles of the naive gap in replicates with the same n and K), `K_eff`, `compute_cpu_s`, `n_lm_calls`.
Additional columns (`src/analyze_dspy.py`): `K_requested`, `train_eq_val` (1 = leakage variant, bootstrapping items = search items), `true_improvement_se` (sqrt of the two truth SEs; ignores their positive correlation, so conservative), `trace_complete`, `trace_winner_equals_reported`, `sim_gap_{A,B}_{mean,lo,hi}` (per pool), `sim_nrep_per_pool`, `gap_in_sim_range`, `truth_ge_maxt_lo1`, `truth_ge_akm_lo1` (1 if the winner's accuracy on the truth items is at least the bound; blank when no bound). `compute_cpu_s` = wall-clock seconds x threads. `dspy_settings.csv`: one row per (optimizer, train_eq_val, n, K_requested): runs, mean/min/max gap over runs, mean improvements, simulated range, number of runs inside it (descriptive; 3 runs per setting).

## Notes on rates
`conclusions_*.csv`: a rate has no nominal level in the sense of a test size: the decision rule is a plain comparison of reported scores, not a test. The 10 % in DESIGN.md section 2 was a tolerance used when writing the design, not a nominal level; draw no nominal line for `false_claim` / `false_given_claim`. Equal-quality-null rows are the `pool_tau == 0` pools: there every claim is false, so `false_given_claim` = 1 by construction and `claim_rate` = `false_claim` is the quantity to read.

## Real-arm files (written by `src/analyze_real.py`)
`cells_real.csv.gz`, `predictors_real.csv`, `pred_err_real.csv` have the columns of the synthetic versions with: `pool` in {A, B, C, A0, B0} (A = 72 prompt-grid configs; B = 80 LLM-proposed instruction suffixes; C = all 176 configs incl. 24 demo-prefixed; A0/B0 = equal-quality nulls built from A/B by `run_real.balanced_null`), `pool_desc`, `cell` (index of the cell in `run_real.cells(mode)`; the cell's random stream is `default_rng([cell, 31, mode_id])`), `alpha` (0.10 in `cells_real.csv.gz`; `cells_real_head.csv.gz` holds the headline cells with alpha 0.10 and 0.05 and more replicates, see `n_reps`), `truth_m` = 3000. The truth target is the accuracy of the deployed config on the 3000 truth items T (a finite sample: SE about 0.9 pt); `truthboot_real.csv.gz` repeats the coverage with T bootstrapped (`coverage2_full_T` as in `cells_real.csv.gz`, `coverage2_T_bootstrap` with 200 resamples of T, `gap_T_bootstrap_sd` the SD of the deployed accuracy over the resamples).
`pred_err_real.csv` adds the predictor `pred_keff_lopo` (K_eff law times one multiplier fitted by least squares on the cells of the other real pools; a null pool is held out together with its parent pool) and `subset` values `all`, `real pools A,B,C`, `null pools A0,B0`, `pool=<A|B|C|A0|B0>`, `proc=<..>`, `K>=8`.
`conclusions_real.csv.gz`: as `conclusions_synth.csv.gz` with `pool` in {A, B, C, A0, B0} instead of the pool-structure columns; the untuned default is config `A_i1_c0` ("Answer with the letter of the correct option." + cue "The answer is "), removed from the searched pool; for B and C it is added as the untuned reference outside the searched pool (B) or removed from it (C).


## `pred_err_ic_<arm>.csv` (post hoc, DESIGN section 16)
Same layout and bootstrap as `pred_err_<arm>.csv` with the predictors `pred_iid`, `pred_keff`, `pred_keff_ic`, `pred_keff_ic_idio`, `pred_tt` and a leading column `ref`: the differences (`mae_minus_ref`, `diff_lo`, `diff_hi`, paired cell bootstrap) are predictor minus `ref` (ref = `pred_keff` or `pred_keff_ic_idio`), `ref_wins_share` = share of cells where `ref` has the smaller absolute error. `matched_with_tt` = True restricts to cells where all five predictors exist.
