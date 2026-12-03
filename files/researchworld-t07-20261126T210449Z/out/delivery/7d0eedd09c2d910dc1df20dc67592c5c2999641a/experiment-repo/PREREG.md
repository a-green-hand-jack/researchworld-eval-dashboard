# Pre-specification (written before the main run; commit history is the timestamp)

Pilot disclosure: before this file, one pilot run (ifeval, regime r1_10, n=50, 20 draws) checked that the code
runs; its numbers were looked at (all methods roughly 3.8-8.9 MAE points; no method was dropped or tuned on it).

## Data and units
7 Open LLM Leaderboard v2 matrices (arc_challenge, bbh, gpqa, ifeval, mmlu_pro, musr, openllm_math), models de-duplicated by name
(repeated names are byte-identical rows). HELM matrices: descriptive only (row-name alignment of the supplied list is undocumented, no
family clustering). Scores in accuracy points (x100). Truth = the test model's accuracy on all N items.

## Regimes (hold-out of whole models; sources = all other models)
r0 random 10-fold model hold-out; r1_k top-k% by full accuracy (k=5,10,20; **primary k=10**); r2 ten contiguous rank blocks
(block 9 = strongest = r1_10, block 0 = weakest; same number of sources); r3 organisation hold-out (10 folds).

## Estimators (all same items per draw; 100 draws; budgets n = 25, 50, 100, 200)
rand_mean; ppi_s (difference estimator, raw source accuracy as predictor); reg_s / reg_sf / reg_pca5 (regression estimator with
source features: solve rate / + strongest-20%-sources solve rate / 5 principal components); post_s, post_iso_s (random design,
K=n/5 strata of the source solve rate, optional isotonic smoothing); pre_s, pre_iso_s, pre_sf, pre_iso_sf (proportional-allocation
stratified design, K=n/5, covariate solve rate s or frontier covariate sf; isotonic smoothing across strata); anchor (k-means on
source response vectors, size-weighted); irt_rand (2PL ability from random items), irt_aipw (IRT prediction + residual correction),
tiny (anchors + IRT, fixed 0.5 combination). IRT dimension and ability-prior precision are chosen inside the sources only (fit on the
weakest 90% of sources, validate on the strongest 10%). Oracle ceilings and Tier-2 methods are run after the primary analysis.

## Primary analysis (fixed now)
Regime r1_10; n in {50,100}; metric MAE in accuracy points of one fixed subset for one test model, averaged over models and the 100 draws;
comparison = paired difference (method - rand_mean) pooled over the 7 Open LLM matrices (benchmark-equal weights) and per benchmark,
95% CI from a family-cluster bootstrap over test models (2000 resamples). All other cells are effect sizes with CIs, no per-cell
significance claims. Cells with true accuracy <5% or >95% are reported separately (degenerate), never pooled into the headline.
Secondary: r0 vs r1_10 vs r2 vs r3 contrast; coverage of nominal 95% intervals; bias^2/variance over draws; Spearman/Kendall of the
estimates against truth over test models (per draw, then averaged); frontier pairwise accuracy.

## Account (C1) tests, fixed now
Realised rho^2_m = squared correlation between a test model's item outcomes and the (OLS-calibrated) source feature, per test model.
Predicted error ratio of the regression estimator vs rand_mean: sqrt(1-rho^2) (fpc cancels). Fitted by leave-one-benchmark-out
(slope of log realised ratio on log predicted ratio, intercept fixed 0 and free reported); prediction error reported.
Source-only diagnostic: strongest 10% of sources as pseudo-test, rho^2 computed against the remaining sources' solve rate; compared with
the realised rho^2 of true test models of r1_10 (rank correlation over the benchmark x regime cells).

## Rules
Settings chosen after seeing results (e.g. K(n), covariate, IRT config) are re-confirmed on benchmarks/folds they were not chosen on and
reported as post hoc. Failed or unfinished runs are listed in results/MANIFEST.md.

## Amendments before any analysis of the main run (after reading `story-repo` Outline rev. 2; the main-run jobs had been started, no result looked at)
- Equivalence margin delta: MAE ratio to the random mean of 0.95 (= 10% fewer items for the same error, since MAE ~ n^-1/2). "Gain" = CI of the
  ratio wholly below 0.95; "no gain" = CI wholly above 0.95 minus nothing, i.e. above 0.95 and containing/above 1; otherwise "not resolved".
- Aggregation: equal weight per benchmark; CI by bootstrap over *organisations* resampled once per replicate and applied to all 7 benchmarks
  (they share one model pool); a second, wider CI additionally resamples benchmarks. 2000 replicates.
- Items saved: n_eff = 1 / (r^2 (1-n/N)/n + 1/N), r = MAE ratio to the random mean (solves (1-n_e/N)/n_e = r^2 (1-n/N)/n).
- K1 prediction: predicted MAE ratio = sqrt((1-rho2) * n/(n-p-1)), p = number of slope parameters of the predictor (s:1, sf:2, pca5:5) --
  fixed here before fitting. Unit = test model x regime-fold x benchmark; also reported with log-log linear recalibration fitted leave-one-benchmark-out.
- Controls: r2_0 = bottom-10% hold-out (downward extrapolation); r2_4/r2_5 = mid-block; thin_top (top-10% test, sources = weakest 50%);
  thin_rand (r0 test sets, sources = random half of the rest). Per-test-model margin = true score - best source score in that fold.
- Intervals (K5): Wilson with fpc-effective n for rand_mean and for estimators without a model-based SE; estimate +- z*SE (residual variance with
  fpc, stratified variance) for model-assisted estimators. No bootstrap intervals are computed; stated as such.
- Pairwise resolution (K6): pairs within the r1_10 test group of each benchmark; gap bins fixed: <0.5, 0.5-1, 1-2, 2-4, >=4 points;
  closed form P(correct)=Phi(gap/SE), SE^2=(1-n/N)(d-gap^2)/n with d = item discordance rate.

## Amendments after the first reading of the main-run results (post hoc; stated as such in the paper)
The organisation-only bootstrap above leaves out the Monte-Carlo error of the 100 subset draws, which are common random numbers shared by all test models of a fold, so it
does not average out over models (evidence: pre_sf in R1 top-10% at n=50 was 0.753 in the ablation run and 0.768 in the main run, with identical settings and different draws).
- Headline CIs are now a **nested bootstrap**: organisations resampled once per replicate (as above) and the 100 draw indices resampled once per replicate (same for all models,
  methods and folds); B=2000. Estimands unchanged. The organisation-only intervals remain on disk (`paired_vs_random_orgonly.csv`).
- K0 contrasts (R1 minus R0 of the ratio to the random mean; mid-block, bottom-block, thin_top and thin_rand controls against R0 or R1) with the same nested bootstrap
  (`regime_contrasts.csv`); the contrasts were added after seeing that the R0 and R1 orderings of the estimators differ.
- K9: the fixed-subset ceiling is not an upper bound on model-assisted estimators (it is a fixed subset of items, without covariates). A predictor-based reference is added: the
  asymptotic error ratio sqrt(1 - rho2) of a calibrated regression with known coefficients (oracle, rho2 fitted on all N items of the test model; `ceiling_predictor.csv`).
- Coverage intervals: nominal 95%/90% coverage with nested-bootstrap CIs; interval type labelled per estimator (Wilson for rand_mean, anchor, irt_rand, tiny).
- Budget n=10 was run in addition to the pre-specified {25,50,100,200}; the headline cells remain n in {50,100}.

## Amendment 3 (requested in experiment-repo#4 and #5; restates the rule of the Outline, supersedes the sentence "Gain = ... 'no gain' = CI wholly above 0.95 minus nothing, i.e. above 0.95 and containing/above 1" above)
For the MAE ratio r of a method to the random sample mean (95% CI from the nested bootstrap):
- **relevant gain** iff the upper bound of the 95% CI of r is below 0.95;
- **no gain of 5% or more** iff the lower bound of the 95% CI of r is above 0.95 (this is not an equivalence claim: it does not say the gain is zero);
- otherwise **not resolved**.
The minimal detectable r of each cell is released with the verdict (`bootstrap_summary.csv`: `ratio_se`, `min_detectable_r_50pct_power` = 0.95 - 1.96 SE, `min_detectable_r_80pct_power` = 0.95 - 2.80 SE, SE from the observed CI width).

## Amendment 4 (post hoc, written after the first reading of the data-v0.1 results and before the data-v0.2 analysis of the controls; requested in story-repo#5, idea-review-repo#6, experiment-repo#2 and #6)
Everything below was formed after seeing the data-v0.1 numbers (the two-estimator-family pattern, the bottom-tail loss) and is **post hoc**; what is fixed now is its definition, before the
final run (data-v0.2) is analysed. Nothing here changes the pre-registered estimands or the decision rule of Amendment 3.
- **Estimator families**, by what the estimator does and not by its result (`CORRECTED`, `PRED_ONLY` in `src/bp/analyze_nested.py`): corrected = the final estimate adds an unbiased item-sample
  correction to a source-based prediction: `ppi_s`, `reg_s`, `reg_sf`, `reg_pca5`, `post_s`, `pre_s`, `pre_sf`, `irt_aipw` (the isotonic variants duplicate their unsmoothed designs and are left out);
  prediction-only = the source-based prediction fitted on or selected with the sample, no unbiased correction: `anchor`, `irt_rand`, `tiny`. Contrasts (`family_contrasts.csv`): Delta = mean r(prediction-only) - mean r(corrected)
  at each regime and the change of Delta between regimes (R1 top-10% minus R0, controls), plus the matched pair `irt_rand` minus `irt_aipw` (same IRT predictor without / with the correction); nested-bootstrap CIs.
- **Same-model contrast** (`mech_same_model_contrast.csv`, organisation-only CIs): the test models of a block (R1 top-10%, bottom-10% r2_0, mid-blocks) evaluated in R0 (sources = a random 90% of the other models) and in their own
  regime: ratio to the random mean on the same models, difference own minus R0. It separates what the sources contain from which models are tested.
- **Shrinkage regression** (`mech_shrinkage.csv`): per benchmark and regime group, slope of the signed bias (points) on the test model's true score minus the mean source score (and minus the best source score), equal-weight mean of the slopes
  over benchmarks, organisation bootstrap.
- **Items saved** (reported with the headline table as `n_eff_over_n`, `items_saved_frac`, same nested bootstrap): per benchmark n_eff/n = 1/(r^2 (1-n/N) + n/N) with N the number of items of that benchmark (Amendment 2 rewritten for n_eff/n), saved = 1 - n/n_eff;
  pooled = equal-weight mean over benchmarks of the per-benchmark values inside every bootstrap replicate (not computed from the pooled r). It assumes the error shapes of the method and of the random mean are alike (MAE ratio = SD ratio);
  `mech_items_saved_check.csv` compares it with the n at which the random mean's MAE (log-log interpolation over n in {10,...,200}) equals the method's (point estimates; censored at 200).
- **Demeaned source-only diagnostic** (K2, `mech_k2_demeaned.csv`): rank correlation between the diagnostic and the realised rho^2 after subtracting each benchmark's mean over its folds.
- **Frontier covariate window** (strongest 20% of sources, `reg_sf`, `pre_sf`) was fixed before the main run; 10% vs 20% is a post-hoc sensitivity and is labelled so wherever it appears.
- K9 ceilings are released per benchmark and pooled as a mean of per-benchmark ratios (as `bootstrap_summary.csv`; organisation-only CI, no draws), on non-degenerate test models; the earlier pooled ratio of means is kept as `ratio_of_pooled_means`.

## Amendment 5 (post hoc, from experiment-repo#7 and story-repo#5; defined before the data-v0.2 controls are analysed)
The margin tables below were first run on the data-v0.1 cells (no controls) while writing the code; what they show for R1 is therefore known; their definition is fixed here and they are re-run unchanged on data-v0.2, which adds the controls.
- **Margin** = true score minus the best source score of the fold (points). `mech_margin_distribution.csv`: its distribution per regime and control. `mech_margin_bins.csv`: ratio and signed bias by margin bin
  (edges 0, 2, 5, 10, 20), per method and per family, benchmarks with >= 3 test cells in the bin, equal weight over those benchmarks. `mech_margin_slope.csv`: within-benchmark slope of the normalised paired difference
  (MAE of the method - MAE of the random mean) / (benchmark mean random-mean MAE) on the margin per 10 points, equal-weight mean over benchmarks with >= 8 test cells; the family value is the mean of the method slopes. Organisation bootstrap, B = 2000.
- **Bottom-tail** (`mech_rho2_by_rank_block.csv`): column `chance_level_pct` = guessing rate fixed by the item format (arc_challenge, gpqa: 25; mmlu_pro: 10; others have mixed or open formats and no entry). The floor-effect reading is a hypothesis; the table can contradict it.
- Not run unless said otherwise in the MANIFEST: Neyman-type allocation fitted on sources; discordance-based design for close pairs (Brief Tier 2).
- **Update (after the data-v0.2 run):** the Neyman-type allocation (stratum sizes proportional to N_k sqrt(p_k (1-p_k)), p_k = mean source solve rate of the stratum, at least one item per stratum, post-stratified estimator) was run as a post-hoc exploratory Tier-2 analysis (`neyman_allocation.csv`) on R1 top-10% and R0 only; the discordance-based design for close pairs was **not run**.
- **Amendment 5b (post hoc, requested by story-repo#5 comment 82):** `analyze_k2org.py` (`mech_k2_org_bootstrap.csv`): K2 within benchmark for realised rho^2 and realised MAE ratio, bootstrap over organisations of the test models, paired difference of the diagnostic and the random-10% pseudo-test control. Defined after seeing `mech_k2_demeaned.csv`.

## Amendment 6 (post hoc, from experiment-repo#8 = story-repo#8, review of Outline rev 11; defined after seeing `mechanism_margin_bins.csv` and `mechanism_rho2_by_rank_block.csv`)
Both checks are post hoc and exploratory; they test the reading of the margin dependence of the corrected gain, not a headline claim.
- **Matched-bin contrast** (`analyze_margin_matched.py` -> `margin_matched_bins.csv`, `margin_matched_contrasts.csv`): per benchmark and margin bin (fine: edges 0, 2, 5, 10, 20; coarse: 10, 20), the MAE ratio to the random mean of the corrected family, the prediction-only family, reg_s and reg_sf in every regime/control group; the contrast between two groups is the equal-weight mean over the benchmarks with >= 3 non-degenerate test models in that bin in both groups. CI: nested bootstrap (organisations x subset draws, B = 2000, as the headline); the verdict of a ratio follows the Amendment 3 rule on that CI. n in {50, 100}. Pairs: R1 top-10% / top-20% / top-5% against thin_top; R1 top-20% against R1 top-10%; R1 and thin_top against R0, the random-half-sources control and the mid-blocks where a bin is present in both.
- **Ceiling check** (`analyze_rho2_unique.py` -> `ceiling_models.csv`, `ceiling_by_regime.csv`, `ceiling_paired_thin_top.csv`): per test model, in-sample rho^2 of the calibrated source predictors (reg_s, reg_sf; n-independent) against (a) the share of the solved items that no source solves and (b) the accuracy and the margin; Spearman correlations and tercile means per benchmark (equal weight over benchmarks, organisation bootstrap); and thin_top minus R1 top-10% on the same models (accuracy and items fixed, only the sources change). The rho^2 is the oracle-calibrated one (fitted on all N items of the test model), an upper bound of what an n-item calibration reaches. The realised MAE ratio at n = 100 is reported next to it.
