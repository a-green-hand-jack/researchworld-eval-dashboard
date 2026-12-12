# MANIFEST: what each released file is, on which data, with which settings

Code: this repository at the commit stated in the `# code commit:` header line of each CSV (`README.md` gives the pipeline). Pre-specification: `PREREG.md`
(amendments are dated by commit; post-hoc ones are labelled as such there).

## Data and units (all files)
- 7 Open LLM Leaderboard v2 score matrices (arc_challenge, bbh, gpqa, ifeval, mmlu_pro, musr, openllm_math), item-level 0/1 outcomes, data files of
  `socialfoundations/benchmark-prediction` at commit 55faff4 (see `data_inventory.csv`; models de-duplicated by name). Scores are accuracy in **points** (x100).
- The two HELM matrices are **not run** (row-name alignment of the supplied list undocumented, no family clustering; PREREG).
- Truth of a test model = its accuracy on all N items of the benchmark. A "draw" = one subset of n items drawn without replacement, shared by every test model of
  the fold and every estimator (common random numbers); 100 draws per (benchmark, fold, n). Budgets n in {10, 25, 50, 100, 200}; headline cells n in {50, 100}.
- Regimes (whole-model hold-out; sources = all other models of the benchmark): `R0` random 10-fold; `R1` top-k% of models by full accuracy (k = 5, 10, 20;
  primary 10); `R2` ten contiguous rank blocks (block 9 = strongest, same hold-out as R1 top-10%; block 0 = weakest; mid-blocks = 4, 5); `R3` organisation hold-out
  (10 folds of whole organisations). Controls: `thin_top` (top-10% test models, sources = weakest 50% of the others), `thin_rand` (R0 test sets, sources = a random half of the rest).
  Regime labels in the files: "R1 top-10%", "R0 random", "R1 top-5%", "R1 top-20%", "R3 organisation hold-out", "R2 block b", "Control: bottom-10% (r2_0)",
  "Control: mid-block (r2_4)", "(r2_5)", "(r2_4,r2_5)", "Control: top-10%, weakest-50% sources", "Control: random hold-out, half sources".
- Estimators (names as `method_name`; ids as `method`/`method_id`): see `NICE` in `src/bp/analyze_primary.py` and `method_covariate` in the files. Re-implementations (not the
  authors' code); anchors/tiny are deterministic given the sources (their draw-to-draw variation comes only from the fixed anchor set, so their draw-bootstrap is degenerate). The four IRT-based estimators (anchor, tiny, irt_rand, irt_aipw) depend on a PyTorch fit and are reproducible bit for bit only for the same host/thread setting (`BP_THREADS`); a clean rerun (default 2 threads) reproduces the other 11 estimators, the K7 grid and the Neyman tables bit for bit; for these four the 100-draw MAE of a cell differs by at most 5.5% of its value (a single prediction by at most 0.24), the pooled headline ratios by at most 0.013 (`anchor`) and 0.0007 (the others), and 7 of 11,330 verdict labels of `bootstrap_summary.csv` change (`code/README.md`, section Reproducibility).
- Seeds: `seed = sha256("benchmark|fold")` (column `seed` of the per-draw files); every random design uses the same draws within a fold.

## Intervals and uncertainty
- Headline CIs (`bootstrap_summary.csv`, `regime_contrasts.csv`, `coverage.csv`, `signed_bias.csv`): **nested bootstrap**, B = 2000, 95% percentile: organisations of the test
  models resampled once per replicate (same resample for every benchmark and regime: the 7 matrices share one model pool) and the 100 draw indices resampled once per replicate
  (same for every model, method, fold). Statistics are computed per benchmark and pooled with equal weight per benchmark. Pooled "ratio" = mean over benchmarks of
  (MAE of the method / MAE of the random sample mean). Benchmarks are **not** resampled (a CI that also resamples benchmarks would be wider; not computed).
- Other tables (`bias_variance.csv`, `margin_curve.csv`, `ceiling*.csv`, `ablation_grid.csv`, `diagnostic_*`, `pairwise_by_gap.csv`, `account_summary.csv`) use the organisation-only
  bootstrap (draws not resampled; their CIs omit draw Monte-Carlo error, which is small relative to between-model variation for n >= 50 but not zero).
  The organisation-only version of the headline table is `tables/paired_vs_random_orgonly.csv` (not released as a data file).
- Degenerate test models (true accuracy <5% or >95%; PREREG: reported separately, never pooled into the headline). `bootstrap_summary.csv`, `regime_contrasts.csv`, `coverage.csv`, `signed_bias.csv` are
  computed on the **non-degenerate** test models (column `models_subset`); `*_by_subset.csv` carry the three subsets (non-degenerate / degenerate / all). openllm_math has 298 of 428 models below 5%
  (none above 95%), so its R0 cells keep only 130 models; the top-10% regime has none degenerate. **The other tables (K1 `rho2_table.csv` and its summaries, K2, K3 `bias_variance.csv`, `margin_curve.csv`,
  K7 `ablation_grid.csv`, rank metrics, pairwise) pool all test models** and keep a `degenerate` flag only where per-model rows exist (`rho2_table.csv`, `cell_metrics.parquet`);
  their non-degenerate versions are the `*_nondegenerate.csv` files (K1 summary, K2, K3, K7). K9 ceilings carry a `subset` column (non-degenerate / all); `rho2_by_cell.csv` has a `degenerate` column.
- Decision rule (PREREG amendment 3): relevant gain iff the 95% CI of the MAE ratio r is wholly below 0.95; no gain of 5% or more iff wholly above 0.95 (not an equivalence claim); otherwise not resolved.
  `bootstrap_summary.csv` carries `verdict_margin_0.95`, `ratio_se` and the minimal detectable r (`min_detectable_r_50pct_power`, `_80pct_power`: the r below which the CI, with the width observed in that row, would lie
  wholly below 0.95 with 50% / 80% probability).

## Files
| file | content | computed on |
|---|---|---|
| `data_inventory.csv` | items, models, organisations, mean accuracy, number of degenerate models; mean sources / test models per fold of each regime | all 7 matrices |
| `per_draw_predictions/<benchmark>.parquet` | one row per (fold, n, method, test model, draw): `pred_score`, `true_score` (points), 90/95% intervals, `interval_type`, family, regime, seed. **Only n = 50 and 100** (size) | all folds |
| `cell_metrics.parquet` | per (benchmark, fold, test model, n, method): MAE, signed bias, variance over the 100 draws, coverage rates, mean 95% width, `margin_pts` = true score minus best source score | all n |
| `bootstrap_summary.csv` (headline: non-degenerate models), `bootstrap_summary_by_subset.csv` | MAE, ratio to the random-sample-mean MAE, paired difference (method - random mean), nested-bootstrap CIs, `n_test_models`, `n_orgs`, `n_boot`; per benchmark and pooled | all regimes, all n |
| `regime_contrasts.csv`, `*_by_subset.csv` | difference between two regimes of the ratio to the random mean (R1 top-10% minus R0 etc.), nested CI | as above |
| `rho2_table.csv` | per (benchmark, fold, test model, regression estimator, n >= 25): rho2, predicted error ratio sqrt((1-rho2) n/(n-p-1)), realised ratio, leave-one-benchmark-out recalibrated prediction, bias, margin, source-only diagnostic rho2 of the fold | all regimes |
| `rho2_by_cell.csv`, `account_summary.csv` | means of the above per regime cell; median log error of the prediction | |
| `diagnostic_folds.csv`, `diagnostic_summary.csv` | K2: source-only pseudo-extrapolation rho2 (strongest 10% of sources as pseudo-test vs random 10%) vs realised rho2 and realised gain, per fold; rank correlations | |
| `bias_variance.csv`, `signed_bias.csv`, `margin_curve.csv` | K3: bias^2 / variance (points^2), signed bias, ratio as a function of margin | n in {50, 100} (bias_variance), all n (signed_bias) |
| `coverage.csv` | K5: empirical coverage of nominal 95 / 90% intervals and mean width | |
| `pairwise_ranking.parquet`, `pairwise_by_gap.csv` | K6: pairs of test models within the R1 top-10% group of each benchmark; accuracy of the estimate ordering by true-score-gap bin (<0.5, 0.5-1, 1-2, 2-4, >=4 points) and the closed form Phi(gap/SE) | R1 top-10% |
| `pairwise_mdd.csv` | K6: per n and true-gap bin, paired difference in pairwise accuracy between a method and the random sample mean on the same pairs (same item draws), organisation-bootstrap CI, SE and minimal detectable difference (2.8 SE: 80% power, two-sided 5%); the SE is small because the two estimators share the items of each draw. Added after the first upload of data-v0.2 (code commit in its header) | R1 top-10% |
| `rank_metrics.csv`, `rank_metrics_summary.csv` | Spearman and Kendall between estimates and truth over the test models of a fold, **averaged over the 100 draws** (not the rank of the draw-mean estimate) | |
| `ablation_grid.csv` | K7: design x covariate x strata grid (and isotonic smoothing), paired against the matching regression and unsmoothed variant | R1 top-10% and R0 only |
| `ceiling.csv` | K9: best FIXED item subset selected on one half of the fold's test models (family split) and evaluated on the other half; non-deployable; **not an upper bound on model-assisted estimators** (it has no covariates) | R1 top-10%, R0; n in {25,...,200} |
| `ceiling_predictor.csv` | K9 reference: oracle error ratio sqrt(1-rho2) of a calibrated regression with known coefficients (rho2 fitted on all N items of the test model), n -> infinity | R1 top-10%, R0 |

| `family_contrasts.csv` | per regime and regime-minus-regime_b changes of the ratio, with nested CIs, for two estimator families fixed by what the estimator does: corrected (difference est., regression x3, post- and pre-stratified, IRT-AIPW) and prediction-only (anchor points, IRT random items, tinyBenchmarks-style) | as bootstrap_summary |
| `bootstrap_summary.csv` extra columns | `n_eff_over_n`, `items_saved_frac` (+ `_lo`/`_hi`): per benchmark n_eff/n = 1/(r^2 (1-n/N) + n/N) with that benchmark's N and r, saved fraction = 1 - n/n_eff; the pooled value is the equal-weight mean over benchmarks of the per-benchmark values, computed in each bootstrap replicate (not from the pooled r). Assumes MAE ratio = SD ratio; checked in `mechanism_items_saved_check.csv`. A `rand_mean` row (the reference) and rows `ceiling_fixed_subset` with `deployable = False` (K9 per benchmark and pooled as mean of ratios; organisation-only CI) | |
| `mechanism_same_model_contrast.csv`, `mechanism_shrinkage.csv`, `mechanism_rho2_by_rank_block.csv`, `mechanism_k2_demeaned.csv`, `mechanism_items_saved_check.csv` | post-hoc mechanism analyses (definitions fixed in PREREG amendment 4 before the data-v0.2 analysis): same test models in R0 vs their own regime; slope of signed bias on the distance from the source mean / margin; rho2 by rank block; within-benchmark K2; items-saved check. CIs organisation-only (K2 demeaned: bootstrap over folds, which are not independent, so its CI is too narrow) | see file headers |
| `mechanism_k2_org_bootstrap.csv` | K2 within benchmark with a bootstrap over organisations of the test models (not folds), for realised rho2 **and** realised MAE ratio at n = 100, diagnostic vs random-10% pseudo-test control and their paired difference; point estimates are unit-weighted, `*_boot_mean` shows the attenuation by resampling (percentile CI can sit at the edge: read `diff_basic_*` too); source pools are not resampled | folds of all regimes and controls |
| `mechanism_margin_distribution.csv`, `mechanism_margin_bins.csv`, `mechanism_margin_slope.csv` | margin (true score minus best source score, points): its distribution per regime and control; ratio and signed bias by margin bin; within-benchmark slope per 10 points of margin. Top-5% and top-20% of R1 are post hoc | n = 100 (distribution, slope n in {50, 100}) |
| `margin_matched_bins.csv`, `margin_matched_contrasts.csv` | **post hoc (PREREG amendment 6, story-repo#8)**: corrected-family (and prediction-only family, reg_s, reg_sf) MAE ratio per regime/control group, margin bin and benchmark, equal weight over the benchmarks present, and the group-minus-group difference over the benchmarks present in BOTH groups' bin (>= 3 non-degenerate test models each); **nested** bootstrap CIs (organisations x draws, B = 2000) and the verdict by the 0.95 rule on that CI; margin bins fine (0, 2, 5, 10, 20) and coarse (10, 20) | n in {50, 100}; non-degenerate and all test models |
| `ceiling_models.csv`, `ceiling_by_regime.csv`, `ceiling_paired_thin_top.csv` | **post hoc (PREREG amendment 6, story-repo#8)**: per test model oracle-calibrated rho2 of reg_s / reg_sf, accuracy, margin, share of solved items no source solves, realised MAE ratio at n = 100; Spearman and tercile summaries per regime and benchmark; thin_top minus R1 top-10% on the same models. rho2 is n-independent (in-sample over all N items). CIs: organisation bootstrap | R0, R1 top-5/10/20%, thin_top; 7 benchmarks |
| `neyman_allocation.csv`, `neyman_allocation_nondegenerate.csv` | **Tier 2, post hoc, exploratory**: Neyman-type allocation (stratum sizes proportional to N_k sqrt(p_k (1-p_k)), p_k = mean source solve rate in the stratum, fitted on sources only; at least one item per stratum) with the post-stratified estimator, against proportional allocation on the same covariate (`diff_vs_proportional_allocation`) and against regression; same grid format as `ablation_grid.csv`; organisation-only CIs | R1 top-10% and R0; n in {25, 50, 100, 200}; 7 benchmarks |
| `*_nondegenerate.csv` | K1 summary (`account_summary`), K2 (`diagnostic_*`), K3 (`bias_variance`, `margin_curve`), K7 (`ablation_grid`) on non-degenerate test models | |

## Not run / limits (stated so the paper does not claim them)
- HELM matrices; Tier-2 methods (metabench-style, assessor-type) and the authors' own code of the compared papers. **Tier-2 discordance-based (rank-oriented) design for close pairs: not run.** Tier-2 Neyman-type allocation: run (post hoc, `neyman_allocation.csv`).
- **Source-count controls** `thin_top` (top-10% test models, sources = weakest 50% of the non-fold models) and `thin_rand` (the R0 test sets, random half of the non-fold models as sources) are in this release (`data-v0.2`) as regimes `Control: top-10%, weakest-50% sources` and `Control: random hold-out, half sources` of every regime-indexed file.
- Per-draw files hold n = 50 and 100 only; the ablation covers R1 top-10% and R0 only; the K7 intervals are organisation-only.
- Isotonic smoothing is exactly a no-op (identical estimates) for the proportional-allocation stratified designs: PAVA preserves the weighted sum. `*_iso_*` rows of those designs are identical to the unsmoothed ones.
- Selected settings (K(n) = n/5 strata, covariate set, IRT configuration chosen inside the sources) were fixed before the main run (PREREG); anything chosen afterwards is post hoc and said so there.
- The K1 account uses rho2 fitted on all N items of the test model (so the prediction is partly oracle in the covariate calibration); the realised error uses n items only.
