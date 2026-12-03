# Pre-declared protocol (written before any real-data error was computed)

Status when written: the matrices were built (`scripts/02_build_matrices.py`, uses missingness only) and the code was smoke-tested on
synthetic matrices.  No held-out error on any real matrix had been computed.  This file's commit time is the declaration time.

## Data and cells
- MTEB: `embeddings-benchmark/results` at commit 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383, 536 model directories with scores, 1291 tasks
  (12 tasks have no metadata in the installed `mteb` 2.27.27 and keep type NA).
- Cell rule (see header of `scripts/02_build_matrices.py`): chosen revision per model (most tasks), evaluation split per task, canonical subsets
  (>= 50% of the models), a cell is valid only if the model covers all canonical subsets, value = mean `main_score` over them.
  Result: 76,585 valid cells in a 536 x 1291 matrix, density 0.111.
- Setting A (dense block, rule sees only the missingness pattern): greedy peeling of the lowest-observed-fraction row/column until fully observed.
  Result: **107 models x 180 tasks**, fully observed (Retrieval 63, Classification 51, Clustering 23, BitextMining 10, PairClassification 9,
  STS 9, Reranking 6, MultilabelClassification 5, InstructionReranking 3, Summarization 1; the task type is the group for the group-transfer setting).
  M_hist is about 85 per fold, so N/M ~ 2: the regime in which the finite-history theory matters.  Ablations on N (random column subsets) and M (history subsampling).
- Setting B (sparse): tasks with >= 40 models, then models with >= 20 of those tasks: 419 models x 593 tasks, density 0.263.
- Second data kind: Open LLM Leaderboard v1 per-model results (`open-llm-leaderboard-old/results`, dataset commit
  23474373f8874f9057d23b97e5a41e911d2721c5), 62 harness tasks (ARC, HellaSwag, 57 MMLU subjects, TruthfulQA, Winogrande, GSM8K).
  Also the v2 table (6 benchmarks), HELM Lite, LiveBench as small checks (N <= 10: they cannot carry the how-large-k curve).
- Standardisation (per-benchmark mean/sd), factor fits, rank choice (5-fold held-out log-likelihood on history rows over r in {1..16}), tuning
  of every baseline, conformal calibration, selection and cost estimates use history rows only.

## Splits
random (5-fold over models, repeated; the unit of replication is the held-out model), family (5-fold over *organisations*: no organisation in both history and test),
temporal (history = earliest 50/65/80% of the models by `release_date`, test = the next 20%; models without a date are excluded and counted).

## Metrics
Primary: RMSE in standardised units over the targets T (T = benchmarks not selected, or the target group), raw-point RMSE, within-model Spearman across targets,
pairwise accuracy ("which history models does the new model beat", per target), top-quartile membership F1, 90% interval coverage of the Gaussian posterior.
Per-model values are averaged over the repeats a model appears in (and over the random draws of the random selector) before any test.

## Comparisons (superseded in part: see deviations 3; the primary family is the 24 comparisons of the Brief, F1-F4 below are exploratory)
Test statistic: paired difference of per-model mean squared error (standardised), FA inference, paired bootstrap over test models (10,000 resamples), two-sided
bootstrap p-value, Holm over the family.
- F1 (selection, MTEB-A random split): greedyA versus each of {random, covered, maxvar, central, kmedoids, pivqr, greedy_ridge} at k in {2, 5, 10, 20}: 28 tests.
- F2 (inference, same selector greedyA): FA versus each of {ridge, avgz, knn, softimpute, svdimpute} at k in {2, 5, 10, 20}: 20 tests.
- F3 (group transfer): target-aware greedyA versus each of {random, covered, central, pivqr, greedyA_blind} per task-type group with >= 8 tasks at k in {3, 8}.
- F4 (cost): cost-aware greedy versus cost-ignorant greedy at equal total cost (budgets = 10%, 25%, 50% of the summed task cost; interpolated error-vs-cost curves): 3 tests.
The same families repeat on the OLL matrix, reported separately.

## Hypotheses and their failure rules
As in `idea-repo` `idea/method_and_theory.md` section 4 (H1-H5) with the tolerances stated there (H1: median relative RMSE gap > 20% over k in {1,2,3,5,8,12,20}, or measured below
the 3c sanity floor beyond its bootstrap CI, or |rank_eff(M) - r_selected| > 2; H5: relative gap <= 10% in >= 90% of cells of the grid spectra x M {30,60,125,500} x SNR(3) x k).
Failures are reported as findings.

## Deviations
Any deviation from this file is listed with its reason in `docs/deviations.md`.
