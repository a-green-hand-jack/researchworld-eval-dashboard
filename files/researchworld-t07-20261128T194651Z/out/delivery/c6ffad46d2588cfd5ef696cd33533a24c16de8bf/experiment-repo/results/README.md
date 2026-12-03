# results/ — what is in each file and how it was computed

All numbers come from `code/` run on the pinned score matrices (benchmark-prediction @ `55faff49`, 13 binary item-score matrices; see `REPRODUCE.md`). Nothing here is typed by hand.

## Decision rule and conditions
* `protocol_frozen.md` — gate rule, endpoints, power statement, protocol facts and the disclosure that a ridge-only pilot gate was seen before the file was written.
* `audit/shapes.csv`, `audit/protocol_facts.csv`, `audit/near_twin.csv`, `audit/data_checksums.sha256` — data audit and cleaning counts, test-set sizes per (benchmark, protocol), split near-twin diagnostic, file checksums.
* `validity/test_validity.txt` — output of `code/tests/test_validity.py` (exact design-unbiasedness by enumeration; synthetic coverage).

## Per-draw results (input of the figures)
`draws/benchmark=<id>/part-<variant>-<predictor>-<cellvariant>-<protocol>.parquet` (a hive-partitioned dataset; `pd.read_parquet("results/draws")`; `benchmark` is the partition, not a column of the files). One row per (method, test model, design draw, interval kind).

| column | meaning |
|---|---|
| `variant` | `default`, or the ablation arm `n1=0.25`, `n1=0.75`, `s1=strat`, `s1=dopt`, `n1=0` (source-mean predictor, no pilot items) |
| `predictor` | `auto` (inner-CV choice among ridge / low-rank logistic on source models), `ridge`, `lowrank`, `none` (baselines and the `n1=0` arm) |
| `suite` | `openllm` or `helm` |
| `N` | items in the benchmark |
| `protocol` | `topk` (extrapolation to the strongest models), `family` (organisation-grouped holdout, 4 splits), `random` (25% random models, 4 splits), `bp_extrap` (the split of the published code) |
| `split_id` | split index (0 for the deterministic top-k and `bp_extrap`) |
| `method` | `random_mean`, `model_only` (source mean, no items; stored once at `n=0`), `reg_random` (benchpred `RandomSamplingAndLearn`), `aipw_published` (benchpred AIPW as published), `aipw_crossfit` (cross-fitted single-phase AIPW), `plugin_n` (prediction averaged over all items, no correction), `twophase_uniform`, `twophase_neyman_shared` / `twophase_neyman_adaptive` (inclusion probabilities proportional to sqrt(v) with floor `alpha`; shared across test models / per model from a calibration curve), `oracle_pi` (inclusion probabilities from the test model's true residuals: an upper bound, not a method), `anchor`, `irt_anchor`, `metabench`, `strat_prop`, `strat_neyman` (single-phase stratified sampling by source item difficulty, 5 strata, proportional / Neyman-by-source allocation; stratified-mean estimator) |
| `alpha` | probability floor (0.2 default, 0.5 sensitivity); NaN otherwise |
| `n` | items run on the test model (two-phase: pilot items + second-phase items); `metabench` may realise fewer than the requested n |
| `model`, `draw` | test model id; design-draw index. Same `draw` = same item permutation for the methods that sample uniformly. Baselines (`anchor`, `irt_anchor`, `metabench`) use their own seeds: draw = seed index (10 seeds; `metabench` is deterministic: 1); `strat_*` use independent seeds (`default_rng([seed, d, 2])`), not the shared item permutation |
| `estimate`, `truth` | estimated and true full-benchmark accuracy |
| `lo90`, `hi90`, `interval` | 90% interval and its kind: `wald` (Hajek variance with finite-population correction), `bootstrap` (rescaled bootstrap of the estimator's terms, basic interval, B=200), `bernstein` (empirical Bernstein, Maurer–Pontil with the finite-population factor). Methods with several kinds have one row per kind with the same estimate (bootstrap and Bernstein rows exist for `random_mean`, `aipw_crossfit`, `twophase_uniform` and the shared/adaptive designs at alpha=0.2). Intervals are not clipped to [0,1]. Point-accuracy summaries must use one row per (method, model, draw). |

Draws per cell: `topk` / `bp_extrap`: 200 draws × 1 split; `family` / `random`: 50 draws × 4 splits; ablations 100 (top-k) or 25×4. n grid {25,50,100,200} (ablations {50,100}).

* `models.parquet` — one row per (benchmark, protocol, split_id, model): `role` (source/test), `family`, `score` (full-benchmark accuracy), `rank` (1 = best of all cleaned models), `n_source`.
* `gate.parquet` — headroom ratio per benchmark × protocol × predictor × variant × n: `kind=source_lomo` is E[v]/(E sqrt v)^2 with v from the source cross-fit residuals (10 folds of source models; the name `source_lomo` is historical); `kind=oracle` uses the test models' true residuals. `n=0` rows are the unweighted mean over the n grid (the value the frozen rule reads). `lo`,`hi`: bootstrap over draws (source) or test models (oracle).
* `diag_v.parquet` — Fig. 6: per test model and source-difficulty quintile (`difficulty_bin`, 0 = hardest fifth by source accuracy, i.e. items ranked by ascending source accuracy; 4 = easiest): mean source-derived v (`v_source`) and the test model's mean squared residual (`v_true`) over the same items.
* `decomp.parquet` — variance decomposition (study outline §2b.3), per test model, averaged over draws: `V_uniform`, `V_shared_a*`, `V_oracle_a*` are the Poisson-form design variances of the two-phase estimate at the same predictor (variance of theta-hat, not N^2 Var); `empvar_*`, `mse_*` the empirical variance and MSE over draws of the estimators.
* `settings.json` — code commit, per-file cell inventory (benchmark, protocol, split, n, draws, test and source model counts, predictor).
* `summary/*.csv` — `analysis` computations from the draws (`code/scripts/40_analyze.py`): `accuracy.csv` (RMSE/MAE/bias per cell, paired RMSE ratios with bootstrap-over-test-models 95% CI), `coverage.csv`, `suite_headline.csv`, `sign_tests.csv`, `gate_decision.csv`, `power.csv`.

## Uncertainty
The test model is the resampling unit; the Monte-Carlo error of the design draws is averaged inside the model unit. Bootstrap B=1000 (suite headline: B=500, joint over model names within a suite).

## Files added by the final analysis (Addendum A of `protocol_frozen.md`)
* `draws/` additionally holds the cells of arm S (`sel`: `sel_{s1,s2,s3}_{plugin,aipw}`), the existing selections run with the plug-in and AIPW (`sel_existing`: `se_{anchor,metabench}_{plugin,aipw}`), and the confirmation run on fresh family splits (`protocol=family2`, seeds 7100–7103, n in {50,100}; labels `confirm_main`, `confirm_baselines`, `confirm_strat`). Arm S is accuracy-only: no intervals. `n_nominal` is the cell's n; `n` the realised item count (pair on `n_nominal`).
* `best_baseline.parquet` / `best_baseline_all.parquet` — best existing baseline per (benchmark, protocol, split, n) among anchor, irt_anchor, metabench, strat_prop, strat_neyman, chosen by source-only inner CV (`17_inner_cv.py`, `43_best_baseline.py`); the second file lists all candidates with their inner RMSE and a `chosen` flag. Test models are not used.
* `summary/units.parquet` — per (variant, benchmark, protocol, n, method, test-model unit) squared error and bias, draw-averaged; the input of `44_m_endpoint.py`.
* `summary/m_*.csv` — claim M: plug-in / cross-fit AIPW (predictor `auto`) vs the best existing baseline and the other references: per benchmark, suite headline (`pooled` = mean of 0.5 log(MSE ratio) over benchmarks and n in {50,100}, joint model bootstrap, B=500), strongest-quartile versions, signed error by model.
* `summary/error_decomp*.csv` — bias/variance of the error and signed error against model strength.
* `summary/s3_*.csv` — S3 vs the selection-effort-matched random control (A2), with the source-resample spread, pseudo-validation versus test RMSE, and gain by model.
* `autopicks/*.csv` — which predictor class and hyper-parameters `auto` picks (share of draws per class, per cell).
* `compute.md` — machine, total compute, wall-clock per group, licences.
