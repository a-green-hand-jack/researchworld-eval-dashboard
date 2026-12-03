# Departures from the Brief (rev. 4) and adaptations of published methods

Facts about what the code in `code/` does, written from the code (`code/bpred/methods.py`, `runner.py`, `analysis.py`, `scripts/aggregate.py`).

## From the pre-registered protocol
| Brief | What was run | Why |
|---|---|---|
| Tuning by leave-one-family-out on sources | grouped **4-fold** CV over source families (extrapolation: one fold "top 20 % of sources held out") | cost: full LOFO multiplies every grid by the number of families (up to ~150); folds are family-blocked so siblings cannot leak |
| Stratify items into H strata by source accuracy, inclusion probabilities pi_i ∝ smoothed sqrt(p(1-p)) mixed with uniform, floor c k/N, systematic sampling | `sade_design`: pi_i ∝ shrunk sqrt(p_i(1-p_i)) (shrink m=20 pseudo-sources towards the benchmark mean) mixed with uniform (mix weight tuned), floor c=0.5, H = max(2, min(5, k//5)) strata, systematic sampling inside strata (implicit stratification) | as in the Brief; H is a fixed function of k |
| SADE estimator fixed-item-model difference estimator, w tuned | IRT (D in {1,3}) item parameters from sources (block-Newton joint MLE, 25 iterations, ridge on item parameters), target ability by MAP on the k answers, `w` in {0,.25,.5,.75,1} tuned on source folds | as in the Brief |
| Holm over 4 contrasts × 2 metrics | Holm over **12** tests per (group, split, S, k): C1(MAE,tau), C2(MAE), C2r(tau; reference SRS+isotonic calibration, since mean-of-sources has no rank), C3a(MAE,tau), C3b(MAE,tau), C4a(MAE,tau), C4b(MAE,tau) | C3 and C4 each contain two separate contrasts; splitting them is more conservative than the Brief's count |
| Group ESS = geometric mean of per-benchmark ESS ratios, CI on the log scale | as stated; per-benchmark ESS ratio truncated at N/k and flagged | – |
| Rank metrics only in partitions with >= 10 targets | as stated (`min_T=10`); tau-b and pairwise accuracies are computed on the first 5 draws per partition for the bootstrap, Spearman on 10 draws (point estimate only) | cost of the family bootstrap |
| >= 50 item draws, >= 20 partitions | R_final=50 draws, 20 partitions for the headline (interp, all sources) and extrapolation; **10 partitions** for few-source (S in {10,30,100}) and `interp_random` cells (Open-LLM benchmarks); HELM runs all cells with 20 partitions | cost; these cells are sensitivity analyses |
| Active evaluation acquisition (Li et al.) only if budget allows | **not run** | not implemented |

## Baselines as implemented (our implementation, same tuning information and the same shared-subset protocol)
- `SRS`, `STRAT` (equal allocation over H strata of source item accuracy, stratified mean), `SRS_CAL_ISO/LIN` (SRS mean mapped to the full score by an isotonic / linear
  map fitted on sources: the source's own k-item SRS mean versus its full score), `SRC_MEAN` (mean of source full scores; constant across targets).
- `KNN_PLAIN/ADJ`: the k items are an SRS draw; the K source models with the smallest Hamming distance to the target on those k answers are its neighbours
  (K in {3,10,30}, tuned on source folds); PLAIN predicts the mean of the neighbours' full scores, ADJ adds the target's k-item mean minus the neighbours' k-item means.
- `BESTK`: **orthogonal matching pursuit** (not an exhaustive best-subset search) on the standardised source matrix picks k items whose linear map predicts
  the source full scores (one fixed subset per k and partition); the map is ridge regression on those k items (ridge strength tuned on source folds).
- `AP` (Anchor Points): spherical k-means (k clusters) over the source columns (centred, unit-norm item vectors, so cosine = correlation); the anchor of a
  cluster is the item nearest its centroid, the weight is the cluster size. The published k-medoids on the correlation matrix is run in the `benchpred` check.
- `TINY_*` (tinyBenchmarks-style): anchors = k-means over the (a, b) item embedding of our IRT fit (D tuned in {1,3}), ability MAP on the anchors;
  `pirt` = lambda * (anchor mean) + (1-lambda) * (IRT mean over the unseen items) with lambda = k/N; `gp` = lambda_gp * (cluster-size-weighted anchor mean) +
  (1-lambda_gp) * pirt with lambda_gp = e²/(v+e²), e = held-out error of the IRT imputation from a nested 80 % source fit, v = mean source-score variance/(4k);
  `TINY_TUNED` picks lambda in {0,.25,.5,.75,1} in `lam * weighted-anchor-mean + (1-lam) * IRT mean over all items` on source folds. Not the published training pipeline.
- `METABENCH`: top-k items by IRT Fisher information (mean over sources); the target's ability by MAP on the k answers; the map from ability to full score is learned
  on sources (isotonic for D=1, ridge on [theta, theta²] otherwise). `ASSESSOR`: logistic regression trained on the target's k answers on the k items, with item features
  from the sources (logit of the item mean, top-5 SVD loadings), prediction = mean over all N items (seen items replaced by the observed answers). Both are adaptations,
  not the published models.
- `benchpred` implementations (code of the data repository, commit 55faff49) are run by `scripts/benchpred_check.py` on the same partitions at the headline
  cell, with their own default hyper-parameters and one coreset draw per partition (`results/tidy_bp/`, exploratory, `benchpred_summary.csv`, `benchpred_contrasts.csv`).
  Coverage at S = all, k = 50: all 13 benchmarks, every BP method on every partition (10 partitions for the Open-LLM and low-signal benchmarks, 20 for HELM; the grid has 20
  for the headline cell, so reference methods in `tidy_bp` use the check's partitions only and differ slightly from `results/tidy`), so the Open-LLM main rows cover 4 of 4
  benchmarks. A group row of a BP method uses the benchmarks on which it ran on every partition (now all of them); the reference methods in the same rows are computed on that
  same benchmark subset. Their `BP_anchor_points_predictor` is not our `AP` (ours is weights-by-cluster-size, comparable to their `anchor_points_weighted`); their `BP_metabench`
  is the published-style pipeline, ours (`METABENCH`) the adaptation above.
  Departures of the check: (1) `BP_metabench` on `bbh` and `mmlu_pro` (and in the S = 30 / 10 cell on every benchmark) is the `--fast_metabench` version: the released code's IRT fit with
  the finite-difference gradient replaced by a column-wise forward difference with the same `maxfun` truncation, because of the run time of the released fit on those two
  benchmarks; it agrees with the released code to 2e-5 on `gpqa`, `legalbench`, `ifeval` and differs on `bbh` partition 0 (the released one ran only there), so a `metabench` figure
  on `bbh` and `mmlu_pro` is of the fast version. (2) The released `metabench` can return fewer than k items (at S = all on `commonsense`, `math`, `openllm_math` only: mean 44.5, 49.7, 37.4, min 35; at S < all at most S - 1) and `lasso` returns its non-zero coefficients
  (fewer than k on some benchmarks); `benchpred_coreset_sizes.csv` lists the sizes, and those methods are not at an equal item budget there. (3) `BP_gpirt` and `BP_pirt` and
  `BP_lasso` ran with the data repository's defaults, one coreset draw per partition, no tuning. Second cell (interp, S = 30 and S = 10, k = 50; `*_S30.csv`, `*_S10.csv`):
  `random_sampling_and_learn`, `lasso`, `metabench` only, 13 benchmarks.
  What the check shows is in the summary files; it does not change any claim about methods in `results/tidy`, but at S = all `BP_metabench` (Open-LLM main ESS factor 3.32
  [2.90, 4.01] at k = 50; fast version on `bbh`, `mmlu_pro`) is above SADE (2.24; paired log-ESS difference -0.40 [-0.59, -0.26]) and ties BESTK (3.31; -0.005 [-0.15, 0.10]);
  `BP_random_sampling_and_learn` (2.37) ties SADE (-0.06 [-0.16, 0.01]) and is below BESTK; `BP_gpirt`, `BP_pirt`, `BP_lasso` are below SADE and BESTK. On HELM and low-signal
  the rows are in `benchpred_summary.csv`.

## Skyline
`ORACLE_IRT_D1/D3`: the target's ability is fitted by MAP on **all N** of its answers under the source-fitted item model, and the full score is the
model's mean probability. It is an **imputation floor** of that item model with perfect ability information, **not** an upper bound on any estimator (an oracle that
chooses the k items with the target's answers could be exact). It answers "could this item model, with all the information of the target, reproduce the score?".

## Diagnosed weaknesses (read before quoting the skyline or the intervals)
- **Skyline is not an upper bound, and it fails on near-chance targets.** `ORACLE_IRT_D1` has a lower ESS ratio than SRS on some benchmarks (e.g. HELM `commonsense`, `mmlu` at k=50, final files) although its MAE is
  smaller (commonsense 0.022 vs 0.036 for SRS). Its squared error is dominated by a few targets: on commonsense 1 % of the targets carry 47 % of the summed squared error (18 % on mmlu, 11 % on gsm), and the worst
  ones are models scoring near the guessing floor (truth 0.22-0.40, predicted +0.3 to +0.5 too high). The ability fit is a converged Newton MAP (steps clipped at 3, 12 iterations; the objective is concave in theta
  for fixed item parameters), so this is misspecification, not an optimiser failure: a 2PL without a guessing parameter maps a near-random answer pattern to a middling ability. SADE's difference form
  corrects this bias (SADE w=0, the pure IRT imputation, has ESS ratio 0.43 vs 1.4 for tuned SADE on commonsense, k=50); the skyline rows should be read as "this item model with all of the target's answers", exactly as defined above.
- **Intervals.** The stated 95 % Wald interval of the tuned SADE (and of SRS_DIFF) under-covers (`coverage.csv`, interp, S=all, k = 10 / 20 / 50 / 100 / 200). Mean over the 13 benchmarks (each benchmark one weight): SADE 0.39 / 0.58 / 0.71 / 0.75 / 0.83,
  SRS_DIFF 0.40 / 0.59 / 0.72 / 0.77 / 0.83, the design-unbiased `SADE_W1` 0.86 / 0.90 / 0.92 / 0.94 / 0.94 and the SRS t interval 0.82 / 0.88 / 0.92 / 0.93 / 0.94. Pooled over all targets (a benchmark with more targets weighs more): SADE 0.24 / 0.48 / 0.63 / 0.67 / 0.79,
  SRS_DIFF 0.25 / 0.50 / 0.64 / 0.69 / 0.79, SADE_W1 0.85 / 0.90 / 0.92 / 0.93 / 0.94, SRS 0.82 / 0.87 / 0.91 / 0.93 / 0.93 (the two weightings differ because the benchmarks with many targets, the Open-LLM ones, are the worst; a text must say which one it quotes).
  Extrapolation (mean over benchmarks, k = 10 ... 200): SADE 0.55 / 0.67 / 0.79 / 0.84 / 0.86, SADE_W1 0.89-0.96, SRS 0.81-0.95. The cause is the shrinkage weight `w < 1`: the plug-in variance is the design variance of the difference estimator and ignores the imputation bias that tuning accepts, so the interval is
  valid only for `w = 1`. No claim of the paper may use the tuned-SADE interval as a confidence interval; claim H is exploratory (Outline) and reports these numbers as they are.
- **BESTK** is OMP + ridge on sources (a deterministic subset per partition), so the family CI of BESTK rows reflects the sampling of target families and the 20 partitions only (no item-draw noise). Leakage audit and positive control: `code/scripts/leak_check.py`, `results/tidy/leak_check.csv`.

## Exploratory follow-up (Brief rev. 8-10; `experiment-repo`#4, #5): design choices the Brief does not fix
All of it is post hoc and exploratory; files: `contrasts_x2.csv`, `adapt_*.csv`, `b2_holm.csv`, `hregime*.csv`, `sibling_split.csv` (`SCHEMA.md`; code `adapt_choice.py`, `aggregate_adapt.py`).
- **ADAPT (sources-only choice among SRS_DIFF, SADE, BESTK).** Outer folds = the family-grouped 4 folds of the grid run (the single top-20 % fold on the extrapolation split; same seeds). Inside the training part of each outer fold every candidate redoes
  all its tuning (SADE: mix weight `alpha`, dimension `D`, `w`; SRS_DIFF: `D`, `w`; BESTK: ridge lambda) by an **inner family-grouped 4-fold CV** (Brief rev. 9 says leave-one-family-out; 4-fold was kept for cost and to match the grid's tuning,
  and the same rule is used for every candidate; inner CV uses `R_tune = 4` item draws as in the grid), is fitted on the training part and scored on the held-out source models by pooled MSE of the full-score prediction at the same k;
  the choice is the smallest score, **ties to SRS_DIFF** (list order SRS_DIFF, SADE, BESTK). A choice is made per (partition, k). The chosen candidate's predictions are those of the grid run (refit on all sources and tuned as when run alone), so only the choice was computed.
  Cells: interp S = all (20 partitions; 20 for HELM at S = 30 and 10, 10 partitions for Open-LLM / low-signal at S = 100, 30, 10) and extrap S = all (20). Not computed for the random split.
- **No-harm.** ESS ratio of ADAPT against 1 (SRS = 1 by construction; the SRS arm's own deviation is the floor `f`): fail when the point estimate is below 1 − f, f = 0.03 at group level, 0.08 at benchmark level, over every interpolation cell (S in {all, 100, 30, 10} that exists, every k <= N/4). `adapt_noharm.csv` lists the share below 1 and each failing cell.
- **Regret.** Group-level ESS ratio of ADAPT / of the best fixed candidate at the same (group, S, k) (best chosen on the targets); the three reference rows are in `adapt_summary.csv` (`regret_*`). "Useful" needs regret >= 0.9 at the three cells (S = all, 30, 10 at k = 50) in a group and at least one fixed rule below 0.9 at one of them (`adapt_verdict.csv`). The regret ratio is a point estimate; its CI was not computed.
- **Choice agreement** = share of (partition, k) where the sources-only choice equals the candidate with the smallest pooled MSE on that partition's targets (ties as in the choice); group value = mean over the group's benchmarks.
- **Data reuse.** ADAPT's menu contains BESTK, which was singled out after the 13 benchmarks were seen, and there is no held-out benchmark: every ADAPT number is exploratory.
- **B2.** `b2_holm.csv`: SADE vs BESTK, family-blocked interpolation, S = all and S = 10 at k = 50, B = 2000 replicates, Holm over the 12 tests (2 cells x 3 groups x MAE and tau-b); the smallest attainable raw p is 2/2001, so the smallest Holm p is 0.012. LOGESS rows are descriptive. S = 10 is the cell of the Brief ("S = 10, k = 50"); the 10 sources are a family-wise subsample of each partition's sources.
- **H-regime.** Each (S, k) cell of `hregime.csv` is scored with its own family bootstrap (B = 1000; same weights for every method). "S" for the S/k ratio is the mean number of sources of the cell (`S_eff`: ~313 for S = all on Open-LLM main).
  **Interpretation of "S about 58 / 30 / 10":** the Brief's S about 58 is HELM's number of sources with all models; Open-LLM main has ~273-313 sources with all models, so an extra cell **S = 58** (20 partitions, same partition seeds, methods SRS, SRS_DIFF, SADE, BESTK, SRS_CAL_ISO only, `run_grid.py --methods`; arrays of a method-subset run are bit-identical to the full run's) was run for the four Open-LLM main benchmarks only,
  and the matched-S/k pairs are all pairs of cells with S_eff/k within a factor 1.5 of each other (different S). The three tests follow Brief rev. 9/10 literally (collapse: CI inside +-0.05; "not distinguishable": CI contains 0 but is wider, half-width given; non-decreasing in S: falsified if the CI of larger-minus-smaller S at fixed k lies below 0; extrapolation below interpolation: CI of the difference below 0 at the same S, k).
  The cells being compared have different partitions (S = all and S = 58: 20 partitions; S = 100, 30, 10 on Open-LLM main and low-signal: 10 partitions drawn with the same seeds, i.e. the first 10 of the 20, but source subsets and, with them, the target sets differ across S); the bootstrap shares family weights across cells, so a difference between S levels can partly reflect which partitions were run, not S alone. Result of the tests: `hregime_tests.csv`.
  Groups other than Open-LLM main are descriptive. By distance bin: `hregime_distbin.csv` compares extrapolation and interpolation targets in the same bin of (target accuracy - median source accuracy), S = all, bins with >= 10 targets in both.
- **Leakage panel extension.** `contrasts_x2.csv` rows `R_KNN_ADJ_random_minus_blocked` (same shared family universe, B = 1000); `sibling_split.csv`: in the random split a target "has a source sibling" if its family label occurs among that partition's source models; ESS and tau-b are scored on the two subsets with the
  same family weights (tau-b per partition with >= 10 subset targets, partitions with fewer than 5 targets in the subset drop out). `legalbench` has no families, so no target there has a sibling by construction; its with-sibling subset is empty and it is left out of the group-level comparison (its share, 0, is printed).
- **Family sensitivity.** `results/sensitivity/family_org/headline_by_heuristic.csv`: the same partitions (same seeds) with models grouped by organisation only (`family_sensitivity.py`), 12 of 13 benchmarks (`legalbench` has no names), S = all, k in {10, 50}, B = 2000. The HELM group there has 5 benchmarks (no legalbench), so it is not the paper's HELM row.

## Exploratory follow-up 2 (Brief rev. 12, `experiment-repo`#7; extras of `story-repo` on `experiment-repo`#4): design choices
Post hoc and exploratory; the 3-candidate files of the section above are unchanged.
- **F1 matching-free H-regime regression** (`hregime_regression.csv`, code `hregime_regression.py`). Open-LLM main (arc_challenge, bbh, ifeval, mmlu_pro), interpolation, methods BESTK, SADE, SRS_DIFF. One row per (benchmark, S level in {10, 30, 58, 100, all}, k in {10, 20, 50, 100}) that exists
  (80 rows; 64 without S = 10); response = log ESS ratio of the cell (truncated at N/k as in `cells.csv`), regressors log `S_eff` (mean number of sources of the cell's partitions; the benchmark's actual source count for S = all) and log k, a benchmark intercept, unweighted within-benchmark OLS.
  Family bootstrap: the group's multinomial family weights are shared by all cells and benchmarks, so one replicate re-fits the regression on a joint resample of families (B = 1000, percentile CI). `theta = beta_S + beta_k`; H-regime says theta = 0.
  Verdict as in Brief rev. 10/12: `collapses` if the CI of theta lies within +-0.05, `not distinguishable` if wider and containing 0, `depends on S and k` otherwise. Sensitivity `without_S10`. The 20-partition cells (S = all, 58) and the 10-partition cells (S = 100, 30, 10) enter with equal weight; the regression is a description of the 20 cells per benchmark, not a model of the ESS surface.
- **F2 ADAPT-4** (`adapt4_*.csv`, code `adapt4_choice.py`, `aggregate_adapt.py --cands SRS,SRS_DIFF,SADE,BESTK --aname ADAPT4 --prefix adapt4`). Same outer folds, seeds, inner grouped 4-fold CV and candidates as ADAPT plus plain SRS; the scores of SRS_DIFF, SADE and BESTK are **read from the ADAPT run** (`/hutian/results_adapt`, no recomputation), `adapt4_choice.py` rebuilds the outer folds from the same seeds (asserting the same number of held-out sources) and adds the SRS score, so the 3-candidate choices differ from ADAPT's only where SRS wins. SRS has nothing to tune, so its choice score is the **exact expected MSE of the SRS sample mean** over the held-out source models,
  `(1 - k/N) s^2 / k` with `s^2` the item-level variance (ddof 1) of each held-out source's answers, pooled like the other scores; the other candidates' scores average 4 item draws (`R_tune = 4`), so the SRS score is noise-free and the others are not. Ties go to SRS, then SRS_DIFF, then SADE, then BESTK. The predictions of the chosen candidate are the grid's (SRS: the `SRS` method).
  Rules as in rev. 9: no-harm floor 0.03 group / 0.08 benchmark; regret = ESS of ADAPT-4 / ESS of the best fixed rule of four at (S, k = 50) for S = all, 30, 10, point estimate, no CI; "useful" needs regret >= 0.9 at the three cells and a fixed rule below 0.9 somewhere. Reference rows in `adapt4_summary.csv`: `regret_SRS` (always SRS), `regret_SRS_DIFF`, `regret_SADE`, `regret_BESTK`; `share_*` = choice shares; `agreement` = share where the sources-only choice equals the candidate with the smallest pooled target MSE (ties as in the choice).
  The `rule` column of the files says `ADAPT4`; the column names `ess_ADAPT`, `regret_ADAPT` are kept generic. Paired contrasts of ADAPT-4 against each fixed rule: `adapt4_contrasts.csv` (B = 2000 at the headline cell, 300 elsewhere as `contrasts_x2.csv`).
- **Extras** (`extra_contrasts.csv`, `extra_tie.csv`; code `aggregate_extra.py`; B = 1000 for every row; family bootstrap with the weights shared across methods, as the other paired contrasts): `E1` SADE vs TINY_TUNED and `E2` SADE vs METABENCH (the adaptations of `DEPARTURES`, not the released implementations: those are in `tidy_bp`); `E3` SADE vs SRS, `E4` SADE vs SRS_CAL_LIN, `E5` SADE vs SRS_CAL_ISO. Metrics MAE (difference in fraction), tau-b, LOGESS (difference of log ESS ratio); levels benchmark and group;
  interp and extrap, S = all, every k that both methods share. `extra_tie.csv` = share of target pairs with exactly equal predictions (`TIE` of `cells.csv`, per benchmark; here mean, min and max over the group's benchmarks).
  **Reading the calibration baselines.** A linear map with positive slope preserves the order of the SRS means, so tau-b of SRS and SRS_CAL_LIN are the same number (E3 and E4 tau rows are equal); the isotonic map has flat steps, hence its ties. `SRSCAL` in `decision.csv` (`SADE_minus_SRSCAL_tau`, column `baseline`) is `SRS_CAL_ISO` on every split, extrapolation included; SRS_CAL_LIN is not used there.

## Known limitations of the data handling
- `legalbench`: no model names, every row its own family.
- Family keys are parsed from names; cross-organisation fine-tunes/merges of one base can sit on both sides of a split.
- Open-LLM `arc_challenge` has a name list with repeats; duplicate rows are merged before splitting.

## Power statement and the SRS check (from the SRS arm only; `code/scripts/power.py`, `results/<tidy>/power.csv`)
- Effective number of independent target families `n_eff = (Σ w_f)² / Σ w_f²`, `w_f` = target models of family f over the partitions. HELM pilot, family-blocked, S=all, k=50:
  six benchmarks have 24 families (legalbench: 79, every model its own), `n_eff` 10–14 per benchmark (69 for legalbench), 18.6 for the group; the HELM extrapolation split has 8–9 families
  (`n_eff` ≈ 5). The smallest detectable ESS ratio (80 % power, two-sided 5 %) is `exp(2.8 c/√n_eff)` with `c` the assumed between-family SD of the log MSE ratio: HELM group 1.18 / 1.38 / 1.92 for
  c = 0.25 / 0.5 / 1.0; HELM extrapolation 1.35 / 1.83 / 3.3 per benchmark. `c` is a planning assumption, not a measurement; the realised family-bootstrap CIs are in `cells.csv`. Where the rule's
  threshold (point ≥ 1.25, CI lower bound > 1) is below the MDE for plausible `c`, the result is reported as inconclusive, not as a null (Outline, risks).
- SRS is the reference, so its ESS ratio must be 1. Pilot values: 0.98–1.02 per benchmark (interp, all, k=50); the family-bootstrap 95 % CI contains 1 for 5 of 6 HELM benchmarks (`math` 0.983 [0.972, 0.998],
  `mmlu` 1.019 [1.000, 1.034] are the exceptions at the interp headline cell): the family bootstrap does not include the Monte-Carlo noise of the R = 50 item draws shared by all targets, so single-method
  ESS CIs are slightly too narrow; the paired contrasts (same draws for all methods) cancel most of it.
